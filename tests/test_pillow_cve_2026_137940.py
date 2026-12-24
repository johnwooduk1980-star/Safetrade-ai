import importlib.metadata
import json
import os
from pathlib import Path

# Windows 3.8+ uses AddDllDirectory for extension dependencies; PATH alone
# does not reliably participate in the DLL search for _imaging.pyd.
_pillow_dll_directory = None
if os.name == "nt":
    dll_dir = os.environ.get("PILLOW_DLL_DIR")
    if dll_dir:
        _pillow_dll_directory = os.add_dll_directory(str(Path(dll_dir)))

from PIL import Image, ImageMath


PINNED_UPSTREAM_COMMIT = "f1d7ae17507a9131ee5f7599dd045a6ef4d40e08"


def test_installed_pillow_is_the_exact_upstream_fix_commit():
    distribution = importlib.metadata.distribution("pillow")
    direct_url = distribution.read_text("direct_url.json")
    assert direct_url, "Pillow must be installed from the immutable upstream fix commit."
    provenance = json.loads(direct_url)
    assert provenance["vcs_info"]["vcs"] == "git"
    assert provenance["vcs_info"]["commit_id"] == PINNED_UPSTREAM_COMMIT
    assert Image.__version__ == "13.1.0.dev0"


def test_upstream_int32_min_division_and_modulo_regression():
    minimum = Image.new("I", (1, 1), -(2**31))
    minus_one = Image.new("I", (1, 1), -1)

    quotient = ImageMath.lambda_eval(
        lambda args: args["minimum"] / args["minus_one"],
        minimum=minimum,
        minus_one=minus_one,
    )
    remainder = ImageMath.lambda_eval(
        lambda args: args["minimum"] % args["minus_one"],
        minimum=minimum,
        minus_one=minus_one,
    )

    assert quotient.getpixel((0, 0)) == -(2**31)
    assert remainder.getpixel((0, 0)) == 0
