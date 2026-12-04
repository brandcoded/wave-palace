"""Slicing and publishing the endless link's pieces."""

import asyncio
from unittest.mock import MagicMock

from app.services import endless_stream


def test_publish_uploads_pieces_before_the_index(tmp_path):
    async def ffmpeg(cmd):
        assert cmd[cmd.index("-c") + 1] == "copy"
        out = tmp_path / "hls"
        (out / "seg0000.ts").write_bytes(b"a")
        (out / "index.m3u8").write_text("#EXTM3U\n#EXTINF:6.0,\nseg0000.ts\n")

    r2 = MagicMock()
    asyncio.run(endless_stream.publish(tmp_path / "v.mp4", tmp_path, "f", r2, ffmpeg))
    calls = [c[0] for c in r2.method_calls]
    assert calls == ["upload_file", "upload_bytes", "delete_old_versions"]
    version = r2.upload_file.call_args.args[1].split("/")[1]
    assert f"\n{version}/seg0000.ts\n" in r2.upload_bytes.call_args.args[0].decode()


def test_cut_points_go_before_the_output():
    cmd = endless_stream.with_cut_points(["ffmpeg", "-c:v", "libx264", "out.mp4"])
    assert cmd[-1] == "out.mp4" and "-force_key_frames" in cmd


def test_only_old_version_folders_are_deleted():
    from app.repositories.r2_repository import R2Repository

    repo = R2Repository.__new__(R2Repository)
    repo._bucket, repo._client = "b", MagicMock()
    keys = ["f/r1/a.ts", "f/r2/a.ts", "f/r3/a.ts", "f/readme"]
    repo._client.get_paginator.return_value.paginate.return_value = [{"Contents": [{"Key": k} for k in keys]}]
    assert repo.delete_old_versions("f/", 2) == 1
    assert repo._client.delete_objects.call_args.kwargs["Delete"] == {"Objects": [{"Key": "f/r1/a.ts"}]}
