"""Tạo hoặc cập nhật năm cảnh báo và diễn tập của dự án UCPE trên máy của chủ dự án."""

import getpass
import logging
import re
import sys
import time
import warnings

import httpx

ACTIONS = (
    'Mở GitHub, tab Actions. Nếu thấy nút "Enable workflow" thì bấm. '
    "Nếu không thì chờ 1 ngày rồi báo Claude."
)
API = "https://healthchecks.io/api/v3"
UPDATE = re.compile(
    re.escape(API) + r"/checks/[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
)
CHECKS = (
    (
        "ucpe-ket-qua",
        "UCPE: kết quả SAI",
        31536000,
        3600,
        "Báo Claude. Đừng dùng số trên app cho tới khi sửa xong.",
    ),
    (
        "ucpe-kich-co",
        "UCPE: dữ liệu gần quá cỡ",
        31536000,
        3600,
        "Báo Claude. App vẫn dùng được.",
    ),
    ("ucpe-kiem-tra", "UCPE: 2 ngày chưa kiểm tra được", 86400, 86400, ACTIONS),
    ("ucpe-cham-diem", "UCPE: ngừng chấm điểm", 86400, 43200, ACTIONS),
    (
        "ucpe-khoa-ghi",
        "UCPE: khóa ghi dữ liệu sắp hết hạn",
        31536000,
        3600,
        'Nói với Claude "gia hạn khóa" rồi làm theo thẻ (khoảng 5 phút).',
    ),
)
DRILL = (
    "ucpe-dien-tap",
    "UCPE: DIỄN TẬP, không phải lỗi thật",
    60,
    60,
    "Chỉ dùng khi diễn tập. Không cần làm gì.",
)


def check_status(response, allowed=(200,)):
    if response.status_code == 401:
        print("Khóa không đúng.")
    elif response.status_code == 403:
        print("Đã hết số cảnh báo cho phép hoặc khóa không có quyền ghi.")
    if response.status_code not in allowed:
        raise ValueError


def save(client, headers, check):
    slug, name, timeout, grace, desc = check
    response = client.post(
        f"{API}/checks/",
        headers=headers,
        json={
            "name": name,
            "slug": slug,
            "tags": "ucpe",
            "desc": desc,
            "timeout": timeout,
            "grace": grace,
            "channels": "*",
            "unique": ["slug"],
        },
    )
    check_status(response, (200, 201))
    print(name, "đã tạo" if response.status_code == 201 else "đã cập nhật")
    return response


def drill(client, headers):
    check = save(client, headers, DRILL).json()
    update = check["update_url"]
    if not UPDATE.fullmatch(update):
        raise ValueError
    try:
        ping = check["ping_url"]
        if not re.fullmatch(r"https://hc-ping\.com/[a-zA-Z0-9_-]+", ping):
            raise ValueError
        # Keep the project's write credential off the separate ping host.
        client.get(ping).raise_for_status()
        print(
            "Đang diễn tập: khoảng 3-4 phút nữa bạn sẽ nhận một email tên "
            '"UCPE: DIỄN TẬP, không phải lỗi thật".',
            flush=True,
        )
        deadline = time.monotonic() + 360
        for _ in range(24):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(15, remaining))
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            response = client.get(update, headers=headers, timeout=min(10, remaining))
            check_status(response)
            if response.json()["status"] == "down":
                # "down" comes from the clock. Another process sends the email a little later, and
                # deleting the check first could cancel it.
                time.sleep(60)
                return True
        return False
    finally:
        check_status(client.delete(update, headers=headers), (200, 204))


def main(argv=None, *, transport=None) -> int:
    if argv or not sys.stdin.isatty():
        print("Hãy chạy trong Terminal, không thêm tham số.")
        return 2
    previous = logging.root.manager.disable
    logging.disable()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            key = getpass.getpass("Nhập khóa API đọc và ghi của dự án: ")
        if not key.strip():
            print("Khóa không đúng.")
            return 1
        with httpx.Client(timeout=10, transport=transport, trust_env=False) as client:
            headers = {"X-Api-Key": key}
            response = client.get(f"{API}/channels/", headers=headers)
            check_status(response)
            channels = response.json()["channels"]
            if not isinstance(channels, list):
                raise ValueError
            if not channels:
                print(
                    "Chưa có nơi nhận cảnh báo. Mở trang Integrations của healthchecks.io, "
                    "thêm email của bạn rồi chạy lại."
                )
                return 1
            print(f"Số nơi nhận cảnh báo: {len(channels)}")
            for check in CHECKS:
                save(client, headers, check)
            try:
                down = drill(client, headers)
            except (Exception, KeyboardInterrupt):
                down = False
            if not down:
                print("Diễn tập chưa đạt. Hãy báo Claude.")
                return 1
            print(
                "Diễn tập xong. Nếu trong hộp thư có email đó (xem cả mục Spam) "
                "thì cảnh báo đã chạy."
            )
    except (Exception, KeyboardInterrupt):
        print("Không thể thiết lập cảnh báo. Hãy thử lại.")
        return 1
    finally:
        logging.disable(previous)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
