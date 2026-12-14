"""Check the metadata consumers actually receive, not the source README."""
from email import policy
from email.parser import BytesParser
from pathlib import Path
import sys
import zipfile


def verify(wheel_path: Path) -> None:
    with zipfile.ZipFile(wheel_path) as wheel:
        metadata_path, = [name for name in wheel.namelist() if name.endswith(".dist-info/METADATA")]
        metadata = BytesParser(policy=policy.default).parsebytes(wheel.read(metadata_path))
    description = metadata.get_payload()
    if not description.strip():
        raise SystemExit("Torque wheel has no long description")
    for term in ("Torque Python SDK", "TorqueAdminClient", "/stats"):
        if term not in description:
            raise SystemExit(f"Torque wheel is missing quickstart documentation: {term}")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
