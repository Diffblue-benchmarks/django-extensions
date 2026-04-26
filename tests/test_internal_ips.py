import pytest

from django_extensions.utils.internal_ips import InternalIPS


def test_init_basic():
    ips = InternalIPS(["192.168.1.0/24", "10.0.0.1"])
    assert len(ips._cidrs) == 2


def test_init_empty():
    ips = InternalIPS([])
    assert ips._cidrs == []


def test_init_sort_by_size():
    ips = InternalIPS(["192.168.1.0/24", "10.0.0.0/8"], sort_by_size=True)
    assert ips._cidrs == sorted(ips._cidrs)


def test_contains_true():
    ips = InternalIPS(["192.168.1.0/24"])
    assert "192.168.1.5" in ips


def test_contains_false():
    ips = InternalIPS(["192.168.1.0/24"])
    assert "10.0.0.1" not in ips


def test_contains_exact_address():
    ips = InternalIPS(["10.0.0.1"])
    assert "10.0.0.1" in ips


def test_hash_raises():
    ips = InternalIPS([])
    with pytest.raises(TypeError):
        hash(ips)


def test_len_single_host():
    ips = InternalIPS(["10.0.0.1"])
    assert len(ips) == 1


def test_len_subnet():
    ips = InternalIPS(["192.168.1.0/24"])
    assert len(ips) == 256


def test_len_multiple():
    ips = InternalIPS(["10.0.0.1", "192.168.1.0/24"])
    assert len(ips) == 257


def test_iter():
    ips = InternalIPS(["10.0.0.1"])
    addresses = list(ips)
    assert len(addresses) == 1


def test_iter_multiple():
    ips = InternalIPS(["10.0.0.0/30"])
    addresses = list(ips)
    assert len(addresses) == 4


def test_iter_cidrs():
    ips = InternalIPS(["192.168.1.0/24", "10.0.0.0/8"])
    cidrs = ips.iter_cidrs()
    assert cidrs == sorted(ips._cidrs)


def test_iter_cidrs_empty():
    ips = InternalIPS([])
    assert ips.iter_cidrs() == []
