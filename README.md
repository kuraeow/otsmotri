# Otsmotri

Otsmotri helps you compare photos across Immich libraries, spot duplicate files and choose which shots to keep from a burst.

**Early development.** The local demo runs on sample photos. The Immich integration is still specific to a custom deployment. The interface is in Russian.

![Otsmotri demo comparing three copies of a landscape](docs/demo.jpg)

## Reviewing a library

- **Duplicates** groups identical files and visually similar shots. Compare them side by side with a synchronized loupe.
- **Quick cleanup** lists personal copies that match a protected Camera original byte for byte. You can exclude individual copies before confirming. The backend checks the files again before moving them to trash.
- **Photo quality** ranks shots within a series. Inspect the sharpness map or compare faces and eyes before deciding which shots to keep.
- **Review** collects possible screenshots, memes and other images for manual sorting.

## Try the local demo

The demo covers duplicate review, quick cleanup and restoration. It uses disposable copies of the bundled photos in `sandbox/`. It does not connect to Immich or include live library analysis.

Tested with Node.js 26, pnpm 11, Python 3 and ImageMagick 7. Run these commands from the repository root.

```sh
pnpm install --frozen-lockfile
python3 prepare.py
pnpm build
HOST=127.0.0.1 PORT=5178 ORIGIN=http://127.0.0.1:5178 node build
```

Open [the demo](http://127.0.0.1:5178). Keep the demo on localhost and use only the sample files.

## Tests

```sh
pnpm test
python3 -B -m unittest discover -s tests
```

## Immich integration

The scripts in `deploy/` document the current two-host setup. They use example addresses and paths. They assume a specific Immich database schema, mounted storage and separate credentials for each account.

The web service has no user login. Anyone who can reach it can see previews and request file moves with the configured accounts. Keep it isolated. Personal copies go to Immich trash. Manual actions on the external Camera library can move files on disk to a separate recovery folder. Do not run the deployment scripts against a live library without reviewing the paths, permissions and backups.

## Credits

Otsmotri is an independent project. See [LICENSE](LICENSE) for the GNU AGPL v3 and [third-party notices](docs/credits.md) for upstream code and demo assets.
