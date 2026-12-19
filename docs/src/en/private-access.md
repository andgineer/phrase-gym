# Use Phrase Gym on your phone

Your phone can open the same Phrase Gym library through [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve).
Keep the computer that runs Phrase Gym awake and connected. You only need Coach running
when you want it to prepare new cards.

**Check who can connect first.** Phrase Gym has no separate login. Anyone allowed to reach
this address can use your library and recordings. Limit access to trusted devices in your
Tailscale network. Use private Serve and keep public Funnel off.

## Set up the private address

Connect the computer and phone to Tailscale. On the computer, check for an existing route.

```bash
tailscale serve status
```

If the default HTTPS address already points to `http://127.0.0.1:8000` for Phrase Gym,
[use that address](#start-phrase-gym-with-the-address). If another app uses that address,
leave it alone. These steps require the default HTTPS address.

If the address is free, [start Phrase Gym](installation.md#start-and-stop) on port 8000.
Open another terminal and create the route once.

```bash
tailscale serve --bg http://127.0.0.1:8000
```

## Start Phrase Gym with the address

Copy the HTTPS address Tailscale shows. Stop Phrase Gym with **Ctrl+C** and restart it
using your address in place of the example. Leave off any trailing slash, path or port.
If you normally use `--data-dir`, keep that option too.

```bash
phrase-gym run --tailscale-origin https://my-laptop.example.ts.net
```

Use this launch command each time you want phone access. The Tailscale route persists
across restarts. To stop sharing this route, follow the
[Tailscale Serve instructions](https://tailscale.com/docs/reference/tailscale-cli/serve#disable-tailscale-serve)
for turning it off.

## Open the library

Visit your HTTPS address on the phone. On iPhone, open it in Safari and choose
**Share** → **Add to Home Screen**. The icon opens Phrase Gym without the browser toolbar.
On Android, browsers with app shortcuts may also offer **Coach** from the icon.

The shortcut still needs the running server. If the page won’t open, check Tailscale
on both devices and compare the address with `tailscale serve status`. If you practised
elsewhere, press **Sync** next to the version to see the latest changes.
