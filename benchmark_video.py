"""Offline /instavideo benchmark. Run from the project directory:

make build IMAGE=kamenka/petrobot:video-perf
docker run --rm -i --network none --cpus 8 --memory 4096m \
    kamenka/petrobot:video-perf python3 - < benchmark_video.py
"""
import asyncio
import contextlib
import os
import statistics
import sys
import tempfile
from pathlib import Path
from time import perf_counter

import ffmpeg
import psutil

from img import Img


async def benchmark(folder):
    bot = Img(folder + '/', 'audio/', 'img/', 'tih/')
    background = next(pic for pic in bot.pics['main'] if 'red-brick-wall' in pic.filename)
    background.bankname = 'main'
    caption = 'Иногда достаточно одной хорошей идеи, чтобы изменить весь день. -- Проверка видео'.encode()
    default = psutil.cpu_count(logical=True)
    print(background.filename, background.size, 'default workers', default, file=sys.stderr)

    async def fixed_background():
        return background

    bot._get_random_image = fixed_background
    convert = bot._frame_bytes
    chunks = bot.chunklist

    def start_frames(*args):
        times['frames'] = perf_counter()
        return chunks(*args)

    def frame_bytes(image):
        start = perf_counter()
        data = convert(image)
        times['rgb'] += perf_counter() - start
        return data

    def progress(percent):
        times[percent] = perf_counter()

    bot.chunklist = start_frames
    bot._frame_bytes = frame_bytes
    counts = list(dict.fromkeys([default, 8, 6, 4]))
    results = {n: [] for n in counts}
    print('workers prep_ms frames_ms pipe_encode_ms rgb_ms_subset mux_ms total_ms MB', file=sys.stderr)
    for i in range(4):
        for n in counts[i:] + counts[:i]:
            times = {'rgb': 0}
            start = perf_counter()
            with await bot.get_random_video_with_text(
                caption, frames_num=30, framerate=25, repeats=30, blur_max=30,
                rainbow=False, flashing=True, bounce=True, bounce_k=1.025,
                audiofile='Dual_Crew_Shining_and_Desire.flac', THREADNUM=n,
                use_cache=False, progress_callback=progress,
            ) as video:
                end = perf_counter()
                path = Path(video.name)
            row = [1000 * x for x in (
                times['frames'] - start, times[20] - times['frames'],
                times[40] - times[20], times['rgb'], times[60] - times[40], end - start,
            )] + [path.stat().st_size / 1e6]
            print(n, *(round(v, 2) for v in row), file=sys.stderr)
            results[n].append(row)
            info = ffmpeg.probe(str(path))
            streams = {s['codec_type']: s for s in info['streams']}
            assert streams['audio']['codec_name'] == 'aac'
            video = streams['video']
            assert (video['codec_name'], video['width'], video['height']) == ('h264', 1080, 1080)
            assert int(video['nb_frames']) == 1800 and abs(float(info['format']['duration']) - 72) < 0.1
            path.unlink()
    for n, rows in results.items():
        print('median', n, *(round(statistics.median(col), 2) for col in zip(*rows)), file=sys.stderr)
    peak = Path('/sys/fs/cgroup/memory.peak')
    if peak.exists():
        print('Container peak MiB', int(peak.read_text()) / 2**20, file=sys.stderr)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder, open(os.devnull, 'w') as sink:
        with contextlib.redirect_stdout(sink):
            asyncio.run(benchmark(folder))
