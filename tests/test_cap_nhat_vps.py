"""Lệnh tắt cập nhật VPS (scripts/cap-nhat-vps.sh): đúng cú pháp bash, đủ các chốt chặn (sao lưu trước, check.sh
trước khi khởi động lại, dừng khi lỗi)."""

import subprocess
from pathlib import Path

TEP = Path(__file__).resolve().parent.parent / "scripts" / "cap-nhat-vps.sh"


def test_cu_phap_bash():
    assert subprocess.run(["bash", "-n", str(TEP)], capture_output=True).returncode == 0


def test_thu_tu_cac_buoc():
    s = TEP.read_text()
    assert "set -euo pipefail" in s
    vi_tri = [s.index(x) for x in ("scripts/sao_luu.py", "git pull --ff-only", "./scripts/check.sh",
                                    "sudo systemctl restart casa-lead")]
    assert vi_tri == sorted(vi_tri)  # sao lưu -> pull -> kiểm -> khởi động lại


def _ten_mien(tmp_path, noi_dung_env, them_env=None):
    """Chạy riêng đoạn tính TEN_MIEN của lệnh tắt với một tệp env giả."""
    import os
    env_tep = tmp_path / "casa-lead.env"
    env_tep.write_text(noi_dung_env)
    s = TEP.read_text()
    doan = s[s.index("# --- tên miền"):s.index("# --- hết tên miền")]
    env = {"PATH": os.environ["PATH"], "ENV_TEP": str(env_tep), **(them_env or {})}
    r = subprocess.run(["bash", "-c", doan + 'echo "$TEN_MIEN"'], capture_output=True, text=True, env=env)
    return r.stdout.strip()


def test_ten_mien_lay_tu_casa_lead_url(tmp_path):
    assert _ten_mien(tmp_path, "CASA_LEAD_DATA=/x\nCASA_LEAD_URL=https://lead.casadeibambini.edu.vn\r\n") \
        == "lead.casadeibambini.edu.vn"  # \r của tệp sửa trên Windows bị bỏ
    assert _ten_mien(tmp_path, "CASA_LEAD_URL=https://casa-lead.duckdns.org/\n") == "casa-lead.duckdns.org"
    assert _ten_mien(tmp_path, "TELEGRAM_BOT_USERNAME=x\n") == "lead.casadeibambini.edu.vn"  # thiếu thì mặc định
    assert _ten_mien(tmp_path, "CASA_LEAD_URL=https://a.vn\n", {"TEN_MIEN": "b.vn"}) == "b.vn"  # đặt tay thắng


def test_khong_mo_duoc_healthz_thi_canh_bao_khong_dung(tmp_path):
    s = TEP.read_text()
    assert '/healthz" | head -1 ||' in s  # pipefail: curl lỗi không được làm lệnh dừng trước dòng "Bản mới"
