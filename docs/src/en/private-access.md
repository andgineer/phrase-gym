# Practise on your phone

Connect your phone and computer to [Tailscale](https://tailscale.com/docs/features/tailscale-serve).
**Phrase Gym has no separate login.** Limit access to trusted devices.
Use private Serve and keep public Funnel off.

On the computer, run `tailscale serve status`. If the default HTTPS address is free,
set up this route once.

```bash
tailscale serve --bg http://127.0.0.1:8000
```

Start or restart Phrase Gym with the HTTPS address Tailscale printed.
Replace the example and omit the trailing slash and path.

```bash
phrase-gym run --tailscale-origin https://my-laptop.example.ts.net
```

Keep the computer awake and open that HTTPS address on your phone.
On iPhone, Safari’s **Share → Add to Home Screen** gives you an app icon.

## Run it on a server

To practise while your computer is off, install Phrase Gym on a Linux server.
You need SSH access with passwordless `sudo` and Tailscale connected on the server.

```bash
phrase-gym deploy ubuntu@203.0.113.10
```

The command prints the private address to open on your phone and the command that
connects Coach on your computer.

To take your library along, first let recordings finish uploading on every device and stop
Phrase Gym and Coach. Add the data folder that Phrase Gym printed when it started.

```bash
phrase-gym deploy ubuntu@203.0.113.10 --library "/path/to/phrase-gym"
```

This works only while the server has no library. Your folder stays unchanged as a fallback.
**From then on, practise only at the new address.**

To upgrade, [upgrade Phrase Gym](installation.md) on your computer and run the command again.
