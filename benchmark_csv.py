"""Measure streaming CSV conversion on generated local data. No network is used."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mib', type=int, default=16, help='Approximate input size in MiB')
    args = parser.parse_args()
    if args.mib < 1:
        parser.error('--mib must be positive')
    try:
        import psutil
    except ImportError:
        psutil = None
    with tempfile.TemporaryDirectory(prefix='markitdown-benchmark-') as temp:
        source, output = Path(temp) / 'sample.csv', Path(temp) / 'sample.md'
        row = b'42,example,' + b'x' * 1012 + b'\n'
        with source.open('wb') as file:
            file.write(b'id,name,description\n')
            for _ in range(args.mib * 1024):
                file.write(row)
        start = time.perf_counter()
        with subprocess.Popen([sys.executable, str(Path(__file__).with_name('offline_converter.py')),
                               str(source), str(output)], stdout=subprocess.DEVNULL) as process:
            peak = 0
            if psutil:
                monitored = psutil.Process(process.pid)
                while process.poll() is None:
                    try:
                        info = monitored.memory_info()
                        peak = max(peak, getattr(info, 'peak_wset', info.rss))
                    except psutil.NoSuchProcess:
                        break
                    time.sleep(0.05)
            if process.wait() != 0:
                raise SystemExit('Conversion failed')
        elapsed = time.perf_counter() - start
        print(f'Input: {source.stat().st_size / 2**20:.1f} MiB')
        print(f'Output: {output.stat().st_size / 2**20:.1f} MiB')
        print(f'Elapsed: {elapsed:.2f} seconds')
        if psutil:
            print(f'Sampled peak working set: {peak / 2**20:.1f} MiB')
        else:
            print('Memory measurement requires the optional local psutil package.')


if __name__ == '__main__':
    main()
