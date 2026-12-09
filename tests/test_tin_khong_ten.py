"""Tin Telegram không chứa tên phụ huynh, thông tin của bé hay SĐT: Telegram có máy chủ ở nước ngoài, Chính sách dữ
liệu của website không cho gửi dữ liệu cá nhân qua đó. Tin ghi mã lead (Lead #12) kèm link mở hồ sơ trong app
(phải đăng nhập, sale chỉ thấy lead của mình). Dữ liệu giả."""

import re
from datetime import date

import pytest

from app import db, dong_bo_messenger, main, nhac_sang
from tests.conftest import csrf, dang_nhap, id_lead

URL = "https://lead.vi-du.vn"


@pytest.fixture
def ca(du_lieu, monkeypatch):
    monkeypatch.setenv("CASA_LEAD_URL", URL)
    conn = db.ket_noi()
    conn.execute("UPDATE nguoi_dung SET telegram_chat_id = 'chat-' || id")
    conn.commit()
    ten = set()
    for r in conn.execute("SELECT ten_ph, ten_be, sdt FROM lead"):
        ten |= {x for x in (r["ten_ph"], r["ten_be"], r["sdt"]) if x}
    return conn, du_lieu, ten


def _khong_ten(tin, ten):
    lo = [x for x in ten if x in tin]
    assert not lo, f"tin Telegram lộ dữ liệu cá nhân: {lo}"
    assert not re.search(r"\(bé ", tin)


def test_tin_messenger_moi_chi_co_co_so_va_gio():
    tin = dong_bo_messenger._tin([{"fb_name": "Mai Thử", "kid_name": "Bé Bơ", "campus": "Cơ sở Mỹ Đình",
                                   "cap_nhat_vn": "03/11/2026 09:15", "customer_id": "1001"}])
    assert "1 phụ huynh" in tin and "- Cơ sở Mỹ Đình · 03/11/2026 09:15" in tin
    assert "Mai Thử" not in tin and "Bé Bơ" not in tin


def test_tin_duoc_giao_lead(ca):
    conn, gui, ten = ca
    lead = id_lead("Đào Thử")
    main._bao_duoc_giao(lead, "Chủ (mẫu)")
    tin = gui[-1][1]
    assert f"Lead #{lead}" in tin and f"{URL}/lead/{lead}" in tin
    _khong_ten(tin, ten)


def test_tin_lead_trung_sdt(ca):
    conn, gui, ten = ca
    cu = conn.execute("SELECT lead.*, nguoi_dung.ten AS ten_sale FROM lead "
                      "LEFT JOIN nguoi_dung ON nguoi_dung.id = lead.sale_id LIMIT 1").fetchone()
    moi = conn.execute("SELECT * FROM lead WHERE id != ? LIMIT 1", (cu["id"],)).fetchone()
    main._bao_trung(moi["id"], dict(moi), [cu])
    tin = gui[-1][1]
    assert f"Lead #{moi['id']}" in tin and f"Lead #{cu['id']}" in tin and f"{URL}/lead/{cu['id']}" in tin
    _khong_ten(tin, ten)


def test_tin_chu_nhac_sale_khong_kem_phan_hoi(ca):
    conn, gui, ten = ca
    lead = id_lead("Đào Thử")
    conn.execute("INSERT INTO cham_soc (lead_id, thoi_gian, tinh_trang, phan_hoi) VALUES (?, ?, ?, ?)",
                 (lead, "2026-11-03 09:00:00", "Đã liên hệ", "Mẹ bé Na hẹn gọi lại, nhà ở Cầu Giấy"))
    conn.commit()
    c = dang_nhap("chu")
    c.post(f"/chu/nhac-sale/{lead}", data={"csrf": csrf(c, "/chu/bo-quen"), "quay_ve": "/chu/bo-quen"})
    tin = gui[-1][1]
    assert f"Lead #{lead}" in tin and f"{URL}/lead/{lead}" in tin and "Đã liên hệ" in tin
    assert "bé Na" not in tin and "Cầu Giấy" not in tin  # phản hồi tự do của sale có thể chứa dữ liệu cá nhân
    _khong_ten(tin, ten)


def test_tin_nhac_sang_nhom_va_rieng(ca):
    conn, _, ten = ca
    kq = nhac_sang.chay(conn, date(2026, 11, 4), thu=True)  # chưa nối nhóm: tin riêng cho chủ và từng sale
    assert kq and any("Lead #" in tin for _, tin in kq)
    for _, tin in kq:
        _khong_ten(tin, ten)
    db.dat_he_thong(conn, "telegram_nhom", "-1001")
    conn.commit()
    (_, tin), = nhac_sang.chay(conn, date(2026, 11, 4), thu=True)
    assert re.search(r"- Lead #\d+ · .*" + re.escape(URL) + r"/lead/\d+", tin)
    _khong_ten(tin, ten)


def test_bam_link_khi_chua_dang_nhap_thi_dang_nhap_xong_ve_dung_lead(du_lieu):
    from fastapi.testclient import TestClient

    from tests.conftest import MK
    c = TestClient(main.app)
    lead = id_lead("Đào Thử")
    r = c.get(f"/lead/{lead}", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/dang-nhap?tiep=%2Flead%2F{lead}"
    trang = c.get(r.headers["location"]).text
    assert f'name="tiep" value="/lead/{lead}"' in trang
    r = c.post("/dang-nhap", data={"csrf": csrf(c, r.headers["location"]), "ten_dang_nhap": "chu", "mat_khau": MK,
                                   "tiep": f"/lead/{lead}"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/lead/{lead}"


@pytest.mark.parametrize("tiep", ["//vi-du.vn/x", "https://vi-du.vn", "/\\vi-du.vn", "lead/1", "/dang-xuat", ""])
def test_tiep_chi_nhan_duong_dan_noi_bo(du_lieu, tiep):
    from fastapi.testclient import TestClient

    from tests.conftest import MK
    c = TestClient(main.app)
    r = c.post("/dang-nhap", data={"csrf": csrf(c), "ten_dang_nhap": "chu", "mat_khau": MK, "tiep": tiep},
               follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/"


def test_dia_chi_cuoi_tin_sang_bo_dau_cach_va_gach_cheo(ca, monkeypatch):
    conn, _, _ = ca
    monkeypatch.setenv("CASA_LEAD_URL", f" {URL}/ \r")
    for _, tin in nhac_sang.chay(conn, date(2026, 11, 4), thu=True):
        assert f"{URL}/ " not in tin and f"{URL}/\n" not in tin and not tin.endswith(f"{URL}/") and "\r" not in tin
