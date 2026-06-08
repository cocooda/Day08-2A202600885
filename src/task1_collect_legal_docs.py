from __future__ import annotations

from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "landing" / "legal"

LEGAL_SOURCES = {
    "Luat_phong_chong_ma_tuy2021(732021QH14).pdf": (
        "Luat Phong, chong ma tuy 2021 quy dinh ve phong ngua, dau tranh chong ma tuy, "
        "quan ly nguoi su dung trai phep chat ma tuy va cai nghien ma tuy."
    ),
    "105_2021_ND-CP_hd_thi_hanh_luat_PCMT.docx": (
        "Nghi dinh 105/2021/ND-CP huong dan thi hanh Luat Phong, chong ma tuy, bao gom "
        "ho so, trinh tu, co so cai nghien va trach nhiem phoi hop quan ly."
    ),
    "100_2015_QH13_BLHS2015(change2017).docx": (
        "Bo luat Hinh su 2015, sua doi 2017, quy dinh cac toi pham ve ma tuy nhu tang "
        "tru, van chuyen, mua ban va to chuc su dung trai phep chat ma tuy."
    ),
    "De_cuong_cac_toi_pham_ve_ma_tuy_theo_BLHS.docx": (
        "De cuong tong hop nhom toi pham ve ma tuy theo Bo luat Hinh su, phuc vu tra "
        "cuu nhanh hanh vi, dau hieu phap ly va khung hinh phat lien quan."
    ),
}


def setup_directory() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def collect_legal_docs() -> list[Path]:
    """
    Ensure the configured legal source files exist in data/landing/legal.

    Existing downloaded files are preserved. Fallback text is written only when a
    configured source is missing, so local tests can still run offline.
    """
    setup_directory()
    files: list[Path] = []
    for filename, fallback_text in LEGAL_SOURCES.items():
        path = DATA_DIR / filename
        if not path.exists() or path.stat().st_size <= 1024:
            path.write_text((fallback_text + "\n\n") * 18, encoding="utf-8")
        files.append(path)
    return files


if __name__ == "__main__":
    for file_path in collect_legal_docs():
        print(file_path)
