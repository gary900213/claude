from datetime import date

from quant import history


def test_falls_back_to_daily_files_when_last_month_not_published(monkeypatch):
    requested_daily = []
    # 月檔：只有 2026-10 有；2026-11 還沒發布（月初的空窗）；更早的月份也沒有（尚未上市）
    monkeypatch.setattr(history, "fetch_zip",
                        lambda rel, base=None, raw=None: b"M" if "2026-10" in rel else None)

    def fake_many(rels, workers=8, base=None, raw=None):
        requested_daily.extend(rels)
        return [b"D"] * len(rels)

    monkeypatch.setattr(history, "fetch_many", fake_many)
    blobs = history.fetch_archive("monthly/X-{y}-{m:02d}.zip", "daily/X-{d}.zip",
                                  date(2026, 1, 1), date(2026, 12, 3))
    # 11 月 30 個日檔 ＋ 12 月 1、2 日的日檔
    assert len([r for r in requested_daily if "2026-11-" in r]) == 30
    assert "daily/X-2026-12-01.zip" in requested_daily and "daily/X-2026-12-02.zip" in requested_daily
    # 很早以前缺月檔（尚未上市）不會去抓日檔
    assert not any("2026-01-" in r for r in requested_daily)
    assert blobs.count(b"M") == 1 and blobs.count(b"D") == 32
