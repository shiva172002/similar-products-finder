# Troubleshooting

| Symptom | Check |
|---|---|
| Port already in use | Open the running server or launch with `--port 8015`. Set `FINDER_TEST_URL` to the matching localhost origin when running browser checks. |
| Admin redirects | Log in again after a restart or expiry. Hosted cookies need HTTPS. |
| One service reports 503 | Sign in and request its extended health flag. Verify the complete bundled model files and Python environment. |
| Browser tests cannot launch Chrome | Check the installed Chrome version, local cached driver and `SE_CHROMEDRIVER`. |
| Docker CLI cannot connect | Start Docker Desktop and check `docker version` for a server response. |
| Metrics differ after data changes | Restore the matching data and artifact versions, then restart the app. |
