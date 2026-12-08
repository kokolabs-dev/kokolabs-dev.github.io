# mm-s02-render: `operator/prop-mm-s02-render-workflow-2026-12-08`

- Branch: `operator/prop-mm-s02-render-workflow-2026-12-08`
- Commit: `923e46e9c012b1edf9969cbefacb3cf6f35d1990`
- Run: https://github.com/kokolabs-dev/kokolabs-dev.github.io/actions/runs/47982118807/attempts/1
- Time (UTC): 2026-12-08T03:52:47Z
- Job status at summary time: failure
- render.py exit code: not run (an earlier step failed; see setup.log / preflight.log)

## No render output

render.py did not produce body.md. Last lines of the logs:

### preflight.log
```
pillow 13.0.0 raqm True fribidi 1.0.13 harfbuzz 14.5.0
font ok: NotoSans-Bold
font ok: NotoSans-Regular
font ok: NotoSansArabic-Bold
font ok: NotoSansArabic-Regular
preflight exit: 0
```
### render.log
```
ERROR: captions.json has no headline for en/prayer, en/focus, en/room, fr/prayer, fr/focus, fr/room, ar/prayer, ar/focus, ar/room, id/prayer, id/focus, id/room (fill from mm-s02-ppo-pack.md section 4)
```
### setup.log
```
Setting up libraqm0:amd64 (0.10.1-1build1) ...
Setting up fonts-noto-core (20201225-2) ...
Processing triggers for libc-bin (2.39-0ubuntu8.12) ...
Processing triggers for fontconfig (2.15.0-1.1ubuntu2) ...

Running kernel seems to be up-to-date.

No services need to be restarted.

No containers need to be restarted.

No user sessions are running outdated binaries.

No VM guests are running outdated hypervisor (qemu) binaries on this host.
Collecting pillow
  Downloading pillow-13.0.0-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl.metadata (9.1 kB)
Downloading pillow-13.0.0-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl (7.1 MB)
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ 7.1/7.1 MB 154.1 MB/s  0:00:00
Installing collected packages: pillow
Successfully installed pillow-13.0.0
```
