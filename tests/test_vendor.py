from mccormick.vendorcheck import verify


def test_vendored_files_unchanged():
    r = verify()
    assert r["problems"] == [] and r["commit"].startswith("38ce2c3")
