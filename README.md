# SafeTorrent

A local Windows torrent/download manager with a browser interface.

## Get the Windows app

1. Open the repository's **Actions** tab.
2. Select **Build SafeTorrent for Windows**.
3. Open the latest successful run.
4. Download the **SafeTorrent-Windows** artifact and extract it.

The EXE is built on GitHub Actions and bundles aria2. You do not need to install Python or aria2 separately to run the packaged app.

## Run

1. Extract the artifact ZIP.
2. Run SafeTorrent.exe.
3. Your browser opens http://127.0.0.1:8765.
4. Paste a magnet link or HTTP(S) URL.
5. Click Browse and choose a destination folder. This is required.
6. Click Start download.

Keep the app's terminal window open while downloads are active. Press Ctrl+C or close the window to stop it.

## Features

- Local-only web interface; downloads run on your PC.
- Magnet links and HTTP(S) URLs.
- Mandatory destination folder before adding a download.
- Pause, resume/retry and remove controls.
- Progress and download speed display.
- No advertisements or account required.

## Speed

SafeTorrent configures aria2 for parallel connections and peer discovery. It cannot guarantee higher speeds than another client. Peer availability, seeders, trackers, ISP limits, storage speed and the source server affect real-world speed.

## Security

- Web server and aria2 RPC bind to localhost only.
- aria2 RPC uses a random per-launch secret.
- This is not an antivirus. Scan downloaded files with Windows Security before opening them.
- Only download content you have permission to access.
- Do not expose local ports 8765 or 16800 to the internet.

## Build

GitHub Actions builds the Windows executable with PyInstaller and bundles aria2c.exe.
