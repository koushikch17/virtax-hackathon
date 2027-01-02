"""A virtax machine with Envoy 1.40.0 in front of Redis, and Envoy issue 50320 in it.

A connection that comes while Envoy's connection limit is switched off is not counted, but
is taken off the count when it closes. The count goes below zero, which reads as the largest
number there is, and from then on Envoy lets nobody in."""
import hashlib
import os
import re
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'mixed'))
from splinter_mix import Failed, capture, disk_from, vx, waited

IMAGE = 'docker.io/library/redis:7.4.2'
ENVOY = 'https://github.com/envoyproxy/envoy/releases/download/v1.40.0/envoy-1.40.0-linux-x86_64'
ENVOY_SHA256 = '8aa137a7d00994ce43f613556f5a120709229f63bedb86eedde5ccbc402c2b80'
CACHE = os.environ.get('SPLINTER_CACHE', '/var/cache/splinter')
FIRST = 'until [ -e /srv/go ]; do sleep 0.2; done; exec /srv/run'


def envoy():
    """The path of Envoy's own release, fetched once."""
    path = os.path.join(CACHE, 'envoy-1.40.0')
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        urllib.request.urlretrieve(ENVOY, path + '.part')
        os.rename(path + '.part', path)
    with open(path, 'rb') as file:
        if hashlib.file_digest(file, 'sha256').hexdigest() != ENVOY_SHA256:
            raise Failed(f'{path} is not the Envoy release it should be')
    return path


def tool(machine, *words, wait=20):
    """Runs machine/tool inside the machine and gives what it said; None when nothing came back."""
    try:
        ran = subprocess.run(['vx', 'machine', 'exec', machine, '--', '/srv/tool', *words],
                             capture_output=True, text=True, errors='replace', stdin=subprocess.DEVNULL, timeout=wait)
    except subprocess.TimeoutExpired:
        return None
    return ran.stdout.strip() if ran.returncode == 0 else None


def health(machine, wait=20):
    """healthy: every new connection is served. sick: none is, and both programs run.
    void: anything else, such as a program that died or no answer at all."""
    said = tool(machine, 'check', wait=wait)
    seen = re.fullmatch(r'answers (\d)/3 programs (\d)/2', said or '')
    if not seen:
        return 'void', 'no answer from the machine'
    if seen[2] != '2':
        return 'void', f'{seen[2]} of 2 programs run'
    return {'3': ('healthy', ''), '0': ('sick', '')}.get(seen[1], ('void', said))


def make(name='envoy', cpus=1, memory='512M', run='run', words=()):
    """A machine that serves, ready to be captured. `run` is its main program in machine/, and `words` are given to that."""
    release = envoy()
    disk = disk_from(IMAGE, name)
    machine = vx('machine', 'create', disk, '--name', name, '--cpus', str(cpus), '--memory', memory, '--user', '0',
                 '--wait', '--command', 'sh', '--', '-c', ' '.join((FIRST, *words)), wait=60)['id']
    for source, mode in ((os.path.join(HERE, 'machine', 'envoy.yaml'), '644'), (os.path.join(HERE, 'machine', 'tool'), '755'),
                         (os.path.join(HERE, 'machine', run), '755'), (release, '755')):
        inside = '/srv/' + {release: 'envoy', os.path.join(HERE, 'machine', run): 'run'}.get(source, os.path.basename(source))
        vx('machine', 'fs', 'write', machine, inside, '--input', source, '--mode', mode, wait=60)
    vx('machine', 'fs', 'write', machine, '/srv/go', '--input', '/dev/null')
    if not waited(lambda: health(machine)[0] == 'healthy', 40):
        raise Failed('Envoy does not serve')
    time.sleep(2)
    return machine


def trigger(machine):
    """The bug: two connections while the limit is off. One is counted all along (machine/run), so
    the count must go two down to be below zero."""
    for words in (('limit', 'false'), ('visit',), ('visit',), ('limit', 'true')):
        tool(machine, *words)
        time.sleep(0.5)


def pair(machine, name='envoy'):
    """The same machine captured while it is healthy, and once it is sick."""
    healthy = capture(machine, f'{name}-healthy')
    trigger(machine)
    time.sleep(1)
    if health(machine)[0] != 'sick':
        raise Failed('the bug did not come')
    time.sleep(1)
    return healthy, capture(machine, f'{name}-sick')
