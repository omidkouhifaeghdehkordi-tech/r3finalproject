#!/usr/bin/env bash
# Rebuild and use the official Robotics III course environment (ROS 2 Jazzy,
# Kautham 5.3.0, kautham_ros, BehaviorTree.CPP 4.11, Fast Downward, Protege)
# on a Linux machine where you are root and Docker is not running, such as a
# Claude Code cloud container. With a working Docker, use the image directly:
#   docker pull upcrobotics/jazzy-dev:roboticsIII
#
#   course_env.sh setup  DIR [--restore-links]   download (1.9 GB), verify, unpack (about 6 GB)
#   course_env.sh copy   DIR PROJECT NAME copy PROJECT to /work/NAME inside the env
#   course_env.sh run    DIR 'COMMAND'    run a command inside, with ROS loaded
#   course_env.sh bt     DIR NAME 1|2     start Kautham, run that problem's BT, stop Kautham
#   course_env.sh umount DIR              REQUIRED before deleting DIR
#
# --restore-links: ask the project owner first. Some machines' tar refuses to create
# absolute symlinks from someone else's archive and saves them as text files, because
# writing through such a link from OUTSIDE the environment can overwrite real system
# files. The environment does not work without them. With the flag, setup turns them
# back into links; afterwards only write to DIR/root/work, or from inside via "run".
#
# Never "rm -rf DIR" while it is mounted: DIR/root/dev is the machine's real /dev.
set -euo pipefail
cmd="${1:?usage: course_env.sh setup|copy|run|bt|umount DIR ...}"; dir="${2:?missing DIR}"; root="$dir/root"

mounts() {
  mountpoint -q "$root/proc" || mount -t proc proc "$root/proc"
  mountpoint -q "$root/dev" || { mount --rbind /dev "$root/dev"; mount --make-rslave "$root/dev"; }
  mountpoint -q "$root/sys" || { mount --rbind /sys "$root/sys"; mount --make-rslave "$root/sys"; }
}
inside() {
  mounts
  env -i TERM=xterm "$(command -v chroot)" "$root" /bin/bash -c "source /work/env.sh; $1"
}

case "$cmd" in
setup)
  mkdir -p "$dir/layers" "$root"
  python3 -I - "$dir" "${3:-}" <<'PY'
import hashlib, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
D = sys.argv[1]; R = D + '/root'; IMG = 'upcrobotics/jazzy-dev'; TAG = 'roboticsIII'
def curl(*a): return subprocess.check_output(['curl', '-fsSL', '--retry', '3', *a])
def token():
    return json.loads(curl('https://auth.docker.io/token?service=registry.docker.io'
                           f'&scope=repository:{IMG}:pull'))['token']
def auth(): return ['-H', 'Authorization: Bearer ' + token()]
man = json.loads(curl(*auth(), '-H', 'Accept: application/vnd.docker.distribution.manifest.v2+json',
                      f'https://registry-1.docker.io/v2/{IMG}/manifests/{TAG}'))
layers = man['layers']
def path(l): return f"{D}/layers/{l['digest'][7:23]}"
def fetch(l):
    for _ in range(4):
        try: curl(*auth(), f"https://registry-1.docker.io/v2/{IMG}/blobs/{l['digest']}", '-o', path(l))
        except subprocess.CalledProcessError: continue
        h = hashlib.sha256()
        with open(path(l), 'rb') as f:
            for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
        if h.hexdigest() == l['digest'][7:]: return
    raise SystemExit('download failed: ' + l['digest'])
with ThreadPoolExecutor(5) as e: list(e.map(fetch, layers))
print('downloaded and verified', len(layers), 'layers', flush=True)
for l in layers:
    subprocess.run(['tar', '-xzf', path(l), '-C', R, '--numeric-owner', '--exclude=dev/*'], check=True)
    for n in subprocess.check_output(['tar', '-tzf', path(l)], text=True).splitlines():
        b = os.path.basename(n)
        if b.startswith('.wh.') and b != '.wh..wh..opq':
            subprocess.run(['rm', '-rf', '--', os.path.join(R, os.path.dirname(n), b[4:]),
                            os.path.join(R, n)])
    os.remove(path(l))
if sys.argv[2] != '--restore-links':
    if not os.path.islink(R + '/usr/bin/awk'):
        raise SystemExit('Unpacked, but tar saved absolute links as plain files, so the environment '
                         'will not run. Read the --restore-links note at the top of this script and '
                         'get the owner\'s approval before using it.')
    print('unpacked; links intact', flush=True); raise SystemExit(0)
fixed = 0
for d, subdirs, files in os.walk(R):
    if d[len(R):] in ('/proc', '/sys', '/dev'): subdirs[:] = []; continue
    for f in files:
        p = os.path.join(d, f)
        if os.path.islink(p): continue
        st = os.stat(p)
        if not 2 <= st.st_size <= 300 or st.st_mode & 0o111: continue
        b = open(p, 'rb').read()
        if b[:1] != b'/' or any(c <= 32 or c > 126 for c in b): continue
        t = b.decode()
        if t.count('/') < 2 and not os.path.lexists(R + t): continue
        os.remove(p); os.symlink(t, p); fixed += 1
print('unpacked; symlinks restored:', fixed, flush=True)
PY
  mkdir -p "$root/work"
  cat > "$root/work/env.sh" <<'ENV'
export HOME=/root LANG=C.UTF-8 LC_ALL=C.UTF-8 PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}" ROS_LOCALHOST_ONLY=1 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export TAMP_WS=/opt/roboticsIII_ws
source /opt/ros/jazzy/setup.bash; source /opt/roboticsIII_ws/install/setup.bash
ENV
  inside 'dpkg-query -W kautham fast-downward ros-jazzy-behaviortree-cpp; ros2 pkg prefix kautham_ros' ;;
copy)
  project="${3:?missing PROJECT}"; name="${4:?missing NAME}"
  [[ ! -e "$root/work/$name" ]] || { echo "/work/$name already exists" >&2; exit 1; }
  cp -a "$project" "$root/work/$name"; rm -rf "$root/work/$name/build" ;;
run) inside "${3:?missing COMMAND}" ;;
bt)
  name="${3:?missing NAME}"; n="${4:?missing problem number}"
  inside "cd /work/$name
    setsid ros2 launch kautham_ros kautham_ros_node.launch.py > /work/$name.server.log 2>&1 & launch=\$!
    for _ in \$(seq 60); do   # wait for the LAST-registered services, not just the process
      [ \$(ros2 service list 2>/dev/null | grep -c '^/kautham_node/[A-Z]') -ge 15 ] && break; sleep 1; done; sleep 2
    timeout 480 ./scripts/run_bt_problem$n.sh --playback fast; rc=\$?
    kill -TERM -- -\$launch; wait \$launch 2>/dev/null; exit \$rc" ;;
umount) for m in proc dev sys; do ! mountpoint -q "$root/$m" || umount -R "$root/$m"; done; echo "unmounted" ;;
*) echo "unknown command: $cmd" >&2; exit 2 ;;
esac
