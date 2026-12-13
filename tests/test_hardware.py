from app.hardware.parser import parse_lscpu, parse_meminfo, parse_lsblk, parse_lspci


def test_parse_lscpu():
    output = """Architecture: x86_64
CPU(s): 8
Core(s) per socket: 4
Socket(s): 1
Model name: Test CPU
CPU max MHz: 4200.0000
CPU MHz: 3800.0000
"""
    data = parse_lscpu(output)
    assert data["model"] == "Test CPU"
    assert data["architecture"] == "x86_64"
    assert data["cores"] == 4
    assert data["threads"] == 8


def test_parse_meminfo():
    data = parse_meminfo("MemTotal:       16777216 kB\nMemAvailable: 8388608 kB\n")
    assert data["total_bytes"] == 16777216 * 1024
    assert data["available_bytes"] == 8388608 * 1024
    assert data["used_bytes"] == 8388608 * 1024


def test_parse_lsblk_nvme():
    output = 'NAME="nvme0n1" TYPE="disk" TRAN="" SIZE="500000000000" FSTYPE="" MOUNTPOINT="" MODEL="Test SSD" ROTA="0"\n'
    data = parse_lsblk(output)
    assert data[0]["interface"] == "NVMe"
    assert data[0]["classification"] == "SSD"


def test_parse_lspci_gpu():
    output = '01:00.0 VGA compatible controller [0300]: NVIDIA Corporation [10de:2684] Test GPU\n'
    data = parse_lspci(output)
    assert len(data) == 1
