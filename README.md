# AnonpheneOS

<img src="branding/anonphene-logo.svg" alt="AnonpheneOS logo: a Doberman with a keyhole on its forehead" width="160">

A private, light Android built on [GrapheneOS](https://grapheneos.org), for Pixels and, as a generic system image, most other phones with an unlockable bootloader.

**Early testing only.** No phone image has been built yet. The two system apps run on the Android emulator, and the rest is source that hasn't been built. Don't put anything you care about on it.

## What it adds to GrapheneOS

- No logs: crash reports and traces live in RAM and are gone at power off
- A hidden Secure Folder locked with a long passphrase and keyfiles, opened by a dialer code, a disguised icon or a tile
- A share sheet that shows only the apps you picked, with no people or recent chats
- Your phone number goes only to apps you allow; others can be given a blank one
- Mobile data as a permission, off by default for installed apps
- The Secure Folder's traffic goes through your main VPN
- Secure deletion, and no screensavers, printing or live wallpapers

[docs/DETAILS.md](docs/DETAILS.md) explains each of these and lists the known limits.

## Phones

Pixels that GrapheneOS supports get the full build with a relocked bootloader. Other phones that shipped with Android 10 or newer and can be unlocked get the GSI. `scripts/check-phone.sh` tells you which fits a connected phone, and [docs/DEVICES.md](docs/DEVICES.md) covers installing.

## Build

You need a Linux PC with about 32 GB of RAM and 350 GB free ([docs/BUILDING.md](docs/BUILDING.md)):

```bash
scripts/build.sh <Pixel codename | gsi | emulator> <GrapheneOS release tag>
```

Tests: `python3 -m unittest discover -s tests`. The apps can be tried on the Android 15 emulator without building the OS ([docs/EMULATOR.md](docs/EMULATOR.md)).

## License

MIT or Apache-2.0, at your option, for AnonpheneOS's own code. GrapheneOS and AOSP keep their own licenses.
