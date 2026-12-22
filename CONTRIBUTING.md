# Contributing

Thanks for helping with Valve Watch! Bug reports, ideas and code are all welcome.

## Report a bug

Please open an issue. The Home Assistant version, the Valve Watch version and the logs
(**Settings → System → Logs**, search for `valve_watch`) help a lot.

## Code

- The integration is plain Python in `custom_components/valve_watch/`, the card is one dependency-free JavaScript file.
- Keep the changes small and focused, and mention them in `CHANGELOG.md`.
- Run the tests: `pip install pytest-homeassistant-custom-component`, then `python -m pytest tests`, and for the card `npm install`, then `npm test`.
- The GitHub workflow `Validate` (Hassfest, HACS and tests) must pass.

## Release

Raise the version in **all three places together**, otherwise open dashboards do not notice the update:

1. `version` in `custom_components/valve_watch/manifest.json`
2. `VERSION` in `custom_components/valve_watch/const.py`
3. `FALLBACK_VERSION` in `custom_components/valve_watch/frontend/valve-watch-card.js`

The test `test_versions_match` fails if they differ. Add a section for the new version at the top of `CHANGELOG.md`.
