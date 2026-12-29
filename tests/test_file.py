from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from s3_reader import File


def test_s3_in_memory() -> None:
    def download(key: str, target: BytesIO) -> None:
        assert key == 'folder/data.bin'
        target.write(b'\x00\xff')

    path = 's3://example-bucket/folder/data.bin'
    with (
        patch('boto3_session.Session') as session,
        patch('tempfile.TemporaryDirectory') as temp_dir,
    ):
        s3 = session.return_value.resource.return_value
        bucket = s3.Bucket.return_value
        bucket.download_fileobj.side_effect = download
        file = File(path, in_memory=True)

    s3.Bucket.assert_called_once_with('example-bucket')
    bucket.download_file.assert_not_called()
    temp_dir.assert_not_called()
    assert file.path == path
    assert file.data == b'\x00\xff'
    file.cleanup()
    assert file.data is None


def test_s3_downloads_to_disk_by_default() -> None:
    with patch('boto3_session.Session') as session:
        bucket = session.return_value.resource.return_value.Bucket.return_value
        file = File('s3://example-bucket/data.bin', file_name='local.bin')

    bucket.download_file.assert_called_once_with('data.bin', file.path)
    bucket.download_fileobj.assert_not_called()
    assert Path(file.path).name == 'local.bin'
    assert file.data is None


def test_http_in_memory() -> None:
    url = 'https://example.org/data.bin'
    with (
        patch('urllib.request.urlopen', return_value=BytesIO(b'')) as request,
        patch('tempfile.TemporaryDirectory') as temp_dir,
    ):
        file = File(url, in_memory=True)

    request.assert_called_once_with(url)
    temp_dir.assert_not_called()
    assert file.path == url
    assert file.data == b''


def test_local_in_memory(tmp_path: Path) -> None:
    path = tmp_path / 'data.bin'
    path.write_bytes(b'local')
    assert File(path, in_memory=True).data == b'local'


def test_default_download_still_uses_a_temporary_file() -> None:
    with patch('urllib.request.urlopen', return_value=BytesIO(b'content')):
        file = File('https://example.org/data.bin')

    path = Path(file.path)
    assert file.data is None
    assert path.read_bytes() == b'content'
    file.cleanup()
    assert not path.exists()
