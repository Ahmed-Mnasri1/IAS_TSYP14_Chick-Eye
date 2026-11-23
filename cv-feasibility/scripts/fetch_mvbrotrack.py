"""List or extract selected files from the official MVBroTrack ZIP over HTTP."""

import argparse
import io
import shutil
import urllib.request
import zipfile
from pathlib import Path


URL = "https://datasets.ilabt.imec.be/broilertracking/MVBroTrack_v2.zip"


class RemoteZip(io.RawIOBase):
    def __init__(self):
        with urllib.request.urlopen(urllib.request.Request(URL, method="HEAD"), timeout=30) as response:
            self.size = int(response.headers["Content-Length"])
        self.position = 0
        self.block_start = -1
        self.block = b""

    def tell(self):
        return self.position

    def seekable(self):
        return True

    def seek(self, offset, whence=io.SEEK_SET):
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.size}[whence]
        if base + offset < 0:
            raise ValueError("Negative archive offset")
        self.position = base + offset
        return self.position

    def read(self, size=-1):
        end = self.size if size < 0 else min(self.size, self.position + size)
        result = bytearray()
        while self.position < end:
            if not self.block_start <= self.position < self.block_start + len(self.block):
                self.block_start = self.position
                last = min(self.size - 1, self.block_start + 1024 * 1024 - 1)
                headers = {"Range": f"bytes={self.block_start}-{last}"}
                with urllib.request.urlopen(urllib.request.Request(URL, headers=headers), timeout=45) as response:
                    expected = f"bytes {self.block_start}-{last}/{self.size}"
                    if response.status != 206 or response.headers.get("Content-Range") != expected:
                        raise OSError("Dataset server did not honor the requested byte range")
                    self.block = response.read()
                if len(self.block) != last - self.block_start + 1:
                    raise OSError("Incomplete byte range from dataset server")
            offset = self.position - self.block_start
            chunk = self.block[offset:offset + end - self.position]
            result.extend(chunk)
            self.position += len(chunk)
        return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("mvbrotrack"))
    parser.add_argument("members", nargs="*", help="Exact archive paths. Omit to list videos.")
    args = parser.parse_args()
    with zipfile.ZipFile(RemoteZip()) as archive:
        if not args.members:
            for entry in archive.infolist():
                if entry.filename.lower().endswith((".mp4", ".avi", ".mkv", ".mov")):
                    print(f"{entry.file_size:>12}  {entry.filename}")
            return
        args.output.mkdir(parents=True, exist_ok=True)
        for member in args.members:
            target = args.output / Path(member).name
            temporary = target.with_suffix(target.suffix + ".part")
            with archive.open(member) as source, temporary.open("wb") as destination:
                shutil.copyfileobj(source, destination)
            temporary.replace(target)
            print(target, flush=True)


if __name__ == "__main__":
    main()
