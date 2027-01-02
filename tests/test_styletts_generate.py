import runpy
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest

from phrase_gym.coach.styletts_speech import SCRIPT


@pytest.mark.parametrize("system", sorted({sys.platform, "win32"}))
@pytest.mark.parametrize("failure", ["", "rate", "nonfinite", "silent"])
def test_cpu_entry_point_uses_exact_preset_and_pcm_contract(monkeypatch, tmp_path, failure, system):
    monkeypatch.setattr(sys, "platform", system)
    request = tmp_path / "input.json"
    request.write_text('{"text":"vidimo se sutra"}', encoding="utf-8")
    samples = MagicMock(ndim=1)
    numpy = Mock()
    numpy.isfinite.return_value.all.return_value = failure != "nonfinite"
    pcm = numpy.clip.return_value.astype.return_value
    pcm.any.return_value = failure != "silent"
    pcm.tobytes.return_value = b"\x01\x00"
    model = Mock(sample_rate=22050 if failure == "rate" else 24000)
    model.synthesize.return_value.numpy.return_value = samples
    load = Mock(return_value=model)
    torch = Mock()
    output = Mock()
    monkeypatch.setitem(sys.modules, "numpy", numpy)
    monkeypatch.setitem(sys.modules, "torch", torch)
    data = tmp_path / "original-data"
    data.mkdir()
    (data / "sr_dict").write_bytes(b"stress rules")
    loader = SimpleNamespace(get_data_path=lambda: str(data))
    monkeypatch.setitem(sys.modules, "espeakng_loader", loader)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(sys.modules, "serbian_tts", SimpleNamespace(SerbianTTS=load))
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), str(tmp_path), str(request)])
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(sys, "stdout", output)
    main = runpy.run_path(str(SCRIPT))["main"]
    if failure:
        with pytest.raises(RuntimeError):
            main()
        output.buffer.write.assert_not_called()
    else:
        main()
        output.buffer.write.assert_called_once_with(b"\x01\x00")
    assert loader.get_data_path() == "espeak-ng-data"
    alias = tmp_path / "espeak-ng-data"
    assert (alias / "sr_dict").read_bytes() == b"stress rules"
    assert alias.is_symlink() == (system != "win32")
    torch.set_num_threads.assert_called_once_with(2)
    torch.manual_seed.assert_called_once_with(42)
    load.assert_called_once_with(model_dir=str(tmp_path), device="cpu")
    model.synthesize.assert_called_once_with("vidimo se sutra", "businessman")
