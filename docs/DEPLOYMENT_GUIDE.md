# Deployment preparation

Use one Linux container with one worker and the supplied data and weights. A private HTTPS container service or a controlled VM can run the same image. Keep the local demo on loopback.

| Option | Fit | Cost driver |
|---|---|---|
| Local Docker Desktop | Classroom and review | Existing workstation, no hosting bill |
| Managed container service | HTTPS, health checks and straightforward version rollout | RAM allocation, instance-hours, registry and traffic |
| Private Linux VM | Full process and reverse-proxy control | Fixed VM, persistent storage and maintenance |
| Sleeping free service | Portfolio experiment if TensorFlow wheel, RAM, image size and startup limits fit | Cold starts and current quota restrictions |

For a classroom demo, use local execution at $0 in hosting fees. Render's published web-service plan lists a free 512 MB instance that sleeps after 15 minutes of inactivity and can take about one minute to restart. Its $7/month Starter service also lists 512 MB. The Windows process reached about 525 MiB of working set across the verification run, so a 512 MB tier is a poor candidate. For a separately approved managed pilot, a 2 GB instance is a more reasonable starting point. Render lists that tier at $25/month before ancillary charges. Cloud Run is a usage-based option with a free allowance. Estimate its billed memory and CPU after measuring the Linux container. [Render free limits](https://render.com/docs/free) · [Render pricing](https://render.com/pricing) · [Cloud Run pricing](https://cloud.google.com/run/pricing)

The Docker Desktop Linux daemon was unavailable during verification, so no image build or clean Linux dependency install is confirmed.

```powershell
docker build -t finder:local .
docker run --rm -p 127.0.0.1:8000:8000 finder:local
Invoke-RestMethod http://127.0.0.1:8000/health
```

For an authorized deployment, sign into the chosen host, connect only the reviewed repository, select the tested commit, build its Dockerfile, provide the host's `PORT`, set `FINDER_HOSTED=1`, provide a unique admin password in the secret store and terminate TLS at a trusted proxy. Configure health at `/health`, verify sign-in, recommendation, one request per model and logout. Check extended health after sign-in. Roll back to the previous image identifier if checks fail. Preserve the old model bundle with that image. Connect CI separately using the included workflow. No automatic deployment is configured.
