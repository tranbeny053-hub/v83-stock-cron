const sessionStatus = document.querySelector("#sessionStatus");
const loginPanel = document.querySelector("#loginPanel");
const loginStatus = document.querySelector("#loginStatus");
const workspace = document.querySelector("#workspace");
const slot = document.querySelector("#slot");
const persistenceStatusBadge = document.querySelector("#persistenceStatusBadge");
const devModeStatus = document.querySelector("#devModeStatus");
const watchlistStorageKey = "ucpe_watchlist_symbols";
const UCPE_FRONTEND_BUILD = "ops-ka1-build-fingerprint";
const calibrationDiagnosticsCacheTtlMs = 60000;
const singleTimeframes = ["15m", "1H", "4H", "1D", "1W", "1M"];
const refreshCooldownMs = 15000;
let refreshReadyAt = 0;
let refreshTimer = null;
let analysisActive = false;
let calibrationDiagnosticsCache = null;
let calibrationDiagnosticsCachedAt = 0;
let calibrationDiagnosticsRequest = null;
let recentRuns = [];
let recentRunsSource = null;
let sessionGeneration = 0;
// The page in Vietnamese. The sentences and labels in this file, and the backend's, keep their
// exact words; what a person reads is looked up in this one table, on the page alone. The table is
// written and swapped whole, between its two marks.
// VI-TABLE-BEGIN
// What the page shows for each English text of the code and of the backend. The key is the text exactly
// as it is written there; a text without an entry is shown as it is. A sentence keeps its meaning: it never
// says more, or less, than the English one; only an error may add what to do next. A figure is carried
// over as it stands, never worked out.
const VI_TEXTS = {
  // Rows of a card, of the detail and of a saved run.
  "Asset · venue": "Coin · sàn",
  Asset: "Coin",
  Venue: "Sàn",
  "cross-checked venues": "đã đối chiếu các sàn",
  "Reference close (Vietnam)": "Giờ đóng nến làm mốc (giờ Việt Nam)",
  "Reference close (UTC)": "Giờ đóng nến làm mốc (giờ quốc tế UTC)",
  "Horizon end (Vietnam)": "Hết kỳ hạn (giờ Việt Nam)",
  "Horizon end (UTC)": "Hết kỳ hạn (giờ quốc tế UTC)",
  Data: "Dữ liệu",
  Storage: "Lưu trữ",
  "In band (inside the decision band)": "Gần như đứng yên (giá cuối kỳ nằm trong khoảng ±)",
  "Up (above the band)": "Lên (cao hơn khoảng đó)",
  "Down (below the band)": "Xuống (thấp hơn khoảng đó)",
  "Evidence level": "Mức bằng chứng",
  "Round-trip cost": "Chi phí mua rồi bán",
  "Cost note": "Ghi chú về chi phí",
  Evidence: "Bằng chứng",
  Calibration: "Hiệu chuẩn",
  Reliability: "Độ tin cậy",
  "Gate disposition (not a market call)":
    "Kết quả của bước kiểm tra (không phải nhận định về thị trường)",
  "Gate disposition (accepted directional permission; not financial advice)":
    "Kết quả của bước kiểm tra (đã có phép nêu hướng giá; không phải lời khuyên tài chính)",
  "Gate action (internal gate token, not a market call)":
    "Mã kết quả kiểm tra (mã nội bộ, không phải nhận định về thị trường)",
  "Gate action (internal gate token; not financial advice)":
    "Mã kết quả kiểm tra (mã nội bộ; không phải lời khuyên tài chính)",
  "Hard blocks (internal gate tokens, not a market call)":
    "Mã các bước đang chặn (mã nội bộ, không phải nhận định về thị trường)",
  "Hard blocks (internal gate tokens; not financial advice)":
    "Mã các bước đang chặn (mã nội bộ; không phải lời khuyên tài chính)",
  "Not assessed (the data cannot support an assessment)":
    "Không đánh giá (dữ liệu không đủ để đánh giá)",
  "Not assessed": "Không đánh giá",
  "Not reported": "Không được báo cáo",
  "Not kept in saved history.": "Không được giữ trong lịch sử.",
  Unavailable: "Không có",
  "n/a": "không có",
  none: "không có",
  yes: "có",
  no: "không",
  Yes: "Có",
  No: "Không",
  View: "Xem",
  OK: "Bình thường",

  // What the view says about the forecast.
  "No accepted forecast": "Chưa có dự báo nào được công nhận",
  "No forecast-quality claim has been accepted for this model and timeframe. The percentages are uncalibrated reference context: not a forecast, not a market signal, and not a reason to act or to avoid acting.":
    "Chưa có bằng chứng nào về chất lượng dự báo được công nhận cho công thức và khung giờ này. Các phần trăm chỉ là số tham khảo chưa hiệu chuẩn: không phải dự báo, không phải tín hiệu thị trường, và không phải lý do để làm hay không làm gì.",
  "No forecast-quality claim has been accepted for this model and timeframe. The percentages are uncalibrated reference context: not a forecast and not a market signal.":
    "Chưa có bằng chứng nào về chất lượng dự báo được công nhận cho công thức và khung giờ này. Các phần trăm chỉ là số tham khảo chưa hiệu chuẩn: không phải dự báo và không phải tín hiệu thị trường.",
  "No forecast-quality claim is accepted for this model and timeframe.":
    "Chưa có bằng chứng nào về chất lượng dự báo được công nhận cho công thức và khung giờ này.",
  "Data cannot support an assessment": "Dữ liệu không đủ để đánh giá",
  "The market data for this analysis are unavailable or insufficient, so nothing here is an assessment of the market.":
    "Dữ liệu thị trường của lần phân tích này không có hoặc không đủ, nên không có gì ở đây là đánh giá về thị trường.",
  "Accepted forecast-quality claim": "Chất lượng dự báo đã được công nhận",
  "Accepted forecast-quality claim for this model and timeframe.":
    "Chất lượng dự báo đã được công nhận cho công thức và khung giờ này.",
  "The percentages carry an accepted forecast-quality claim for this model and timeframe. They carry no directional permission.":
    "Các phần trăm có bằng chứng về chất lượng dự báo đã được công nhận cho công thức và khung giờ này. Chúng không có phép nêu hướng giá.",
  "Accepted forecast with directional permission":
    "Dự báo đã được công nhận, có phép nêu hướng giá",
  "The percentages carry an accepted forecast-quality claim and a separately accepted directional permission for this model and timeframe.":
    "Các phần trăm có bằng chứng về chất lượng dự báo đã được công nhận, và một phép nêu hướng giá được công nhận riêng, cho công thức và khung giờ này.",
  "The directional permission is not financial advice: it never tells you to trade.":
    "Phép nêu hướng giá không phải lời khuyên tài chính: nó không bao giờ bảo bạn mua bán.",
  "Directional evidence is under review (the directional hold is active).":
    "Bằng chứng về hướng giá đang được xem lại (đang tạm giữ).",
  "Directional evidence under review (the hold is active)":
    "Bằng chứng về hướng giá đang được xem lại (đang tạm giữ)",
  "Uncalibrated heuristic: its accuracy has not been established on resolved outcomes.":
    "Công thức ước chừng chưa hiệu chuẩn: chưa xác lập được độ chính xác trên các kết quả đã chấm điểm.",
  "No profitability claim.": "Không khẳng định là có lãi.",
  "Model readiness: Heuristic (uncalibrated) — not validated.":
    "Công thức ước chừng (chưa hiệu chuẩn), chưa được kiểm chứng.",
  "⚠️ Uncalibrated heuristic — these percentages are momentum-based estimates over a multi-bar horizon, not validated forecasts. Not financial advice. No profitability claim.":
    "⚠️ Công thức ước chừng chưa hiệu chuẩn: các phần trăm này ước lượng theo đà giá trong nhiều cây nến, không phải dự báo đã được kiểm chứng. Không phải lời khuyên tài chính. Không khẳng định là có lãi.",
  "In band: the close at the horizon ends within +/- the decision band of the reference close. Up: above it. Down: below it.":
    "Gần như đứng yên: giá đóng nến cuối kỳ hạn nằm trong khoảng ± quanh giá làm mốc. Lên: cao hơn khoảng đó. Xuống: thấp hơn khoảng đó.",
  "Not assessed: the data cannot support an assessment, so no range or probability is shown.":
    "Không đánh giá: dữ liệu không đủ để đánh giá, nên không hiện khoảng giá hay xác suất nào.",
  "Up/Down/In band are uncalibrated heuristic estimates for the terminal close ~6 bars ahead on this timeframe: Up ends above the decision band, Down below it, In band inside it (a terminal outcome, not a clock timeout). Not a forecast, not expected return, and not a trade recommendation.":
    "Lên, xuống và gần như đứng yên là số ước chừng chưa hiệu chuẩn cho giá đóng nến sau khoảng 6 cây nến của khung giờ này: lên là cao hơn khoảng ±, xuống là thấp hơn, gần như đứng yên là nằm trong khoảng đó (tính theo giá lúc cuối kỳ, không phải hết giờ chờ). Không phải dự báo, không phải mức lời mong đợi và không phải khuyến nghị giao dịch.",
  "Estimated round-trip cost (2 x taker fee + slippage) as a fraction of the notional traded; it is also the decision band around the reference close.":
    "Chi phí ước tính cho một lần mua rồi bán (2 lần phí khớp lệnh + trượt giá), tính theo phần trăm số tiền giao dịch; đây cũng là khoảng ± quanh giá làm mốc.",
  "This cost is fees only, and so is the decision band it sets: slippage could not be estimated from the order book.":
    "Chi phí này chỉ gồm phí, và khoảng ± đi theo nó cũng vậy: không ước tính được trượt giá từ sổ lệnh.",

  // The gates. "Cảnh báo rủi ro" only where the English names a risk gate.
  "Evidence gate": "Kiểm tra bằng chứng",
  "directional skill is not established for this model and timeframe":
    "chưa xác lập được khả năng đoán hướng giá cho công thức và khung giờ này",
  "Directional skill is not established for this model and timeframe.":
    "Chưa xác lập được khả năng đoán hướng giá cho công thức và khung giờ này.",
  "Directional skill is not established for this model and timeframe. Its verdict and counts are not kept in saved history.":
    "Chưa có bằng chứng app đoán đúng hướng giá ở khung này.",
  "Predictive performance has not been validated for this reference. Its evidence is not kept in saved history.":
    "Chưa kiểm chứng khả năng dự đoán của số tham khảo này. Bằng chứng của nó không được giữ trong lịch sử.",
  "Predictive performance has not been validated for this reference.":
    "Chưa kiểm chứng khả năng dự đoán của số tham khảo này.",
  "predictive performance has not been validated for this reference":
    "chưa kiểm chứng khả năng dự đoán của số tham khảo này",
  "The directional-skill evidence gate is active, but its verdict is unavailable.":
    "Bước kiểm tra bằng chứng về hướng giá đang chặn, nhưng không có kết luận của nó.",
  "Directional candidates are paused while evidence is being corrected. Diagnostic evidence, when available, is still reported.":
    "Phần nêu hướng giá đang tạm dừng trong lúc bằng chứng được sửa. Số liệu chẩn đoán, khi có, vẫn được báo.",
  "Directional evidence under review": "Bằng chứng về hướng giá đang được xem lại",
  "The liquidity gate is active: this saved record does not hold a readable liquidity measurement.":
    "Bước kiểm tra thanh khoản đang chặn: bản ghi đã lưu này không có số đo thanh khoản đọc được.",
  "One or more hard gates are active.": "Có ít nhất một bước kiểm tra bắt buộc đang chặn.",
  "No hard gate is active.": "Không có bước kiểm tra bắt buộc nào đang chặn.",
  "The gates' disposition, not a market call: a gate outcome is not a forecast to act on.":
    "Đây là kết quả của bước kiểm tra, không phải nhận định về thị trường: nó không phải dự báo để làm theo.",
  "The gates' disposition: hard gates outrank everything shown.":
    "Đây là kết quả của bước kiểm tra: các bước kiểm tra bắt buộc đứng trên mọi thứ đang hiện.",
  "The gates' disposition, with an accepted directional permission for this model and timeframe. Not financial advice: it never tells you to trade, and hard gates outrank everything shown.":
    "Đây là kết quả của bước kiểm tra, có phép nêu hướng giá đã được công nhận cho công thức và khung giờ này. Không phải lời khuyên tài chính: nó không bao giờ bảo bạn mua bán, và các bước kiểm tra bắt buộc đứng trên mọi thứ đang hiện.",
  "No gate result can be read from this saved analysis, so no gate framing is shown.":
    "Không đọc được kết quả kiểm tra từ lần phân tích đã lưu này, nên không hiện kết quả nào.",
  "This is a hard gate, but its description is unavailable.":
    "Đây là một bước kiểm tra bắt buộc, nhưng không có phần mô tả.",
  "Safety shutdown is active": "Công tắc dừng khẩn cấp đang bật",
  "Analysis is blocked because the system-wide safety shutdown is active.":
    "Bị chặn vì công tắc dừng khẩn cấp của toàn hệ thống đang bật.",
  "Protective mode is active": "Hệ thống đang ở chế độ bảo vệ",
  "Analysis is blocked while the system is in protective mode.":
    "Bị chặn trong lúc hệ thống ở chế độ bảo vệ.",
  "A required data provider is degraded": "Một nguồn dữ liệu cần thiết đang trục trặc",
  "Analysis is blocked because a required data provider is not operating normally.":
    "Bị chặn vì một nguồn dữ liệu cần thiết không hoạt động bình thường.",
  "Required evidence is unavailable": "Thiếu dữ liệu cần thiết",
  "Analysis is blocked because the available inputs are not sufficient for an assessment.":
    "Bị chặn vì dữ liệu đầu vào chưa đủ để đánh giá.",
  "Liquidity is not viable": "Thanh khoản không đạt",
  "Analysis is blocked because current liquidity does not meet the required bar.":
    "Bị chặn vì thanh khoản hiện tại không đạt mức yêu cầu.",
  "Extreme-move risk is too high": "Nguy cơ giá biến động cực mạnh quá cao",
  "Analysis is blocked because extreme-move risk exceeds the permitted level.":
    "Bị chặn vì nguy cơ giá biến động cực mạnh vượt mức cho phép.",
  "Execution cost is too high": "Chi phí mua bán quá cao",
  "Analysis is blocked because the estimated execution cost exceeds the permitted level.":
    "Bị chặn vì chi phí mua bán ước tính vượt mức cho phép.",
  "Liquidity could not be measured": "Không đo được thanh khoản",
  "Analysis is blocked because the order-book data needed to measure liquidity are unavailable. This is missing data, not a finding about the market.":
    "Bị chặn vì không có dữ liệu sổ lệnh để đo thanh khoản. Đây là thiếu dữ liệu, không phải nhận định về thị trường.",
  "Analysis is blocked because the order book that was served has a spread outside the range the liquidity measure accepts, so liquidity was not measured from it: this is unusable data, not a finding about the market.":
    "Bị chặn vì sổ lệnh nhận được có chênh lệch mua bán nằm ngoài mức mà phép đo chấp nhận, nên không đo thanh khoản từ đó: đây là dữ liệu không dùng được, không phải nhận định về thị trường.",
  "Liquidity gate": "Kiểm tra thanh khoản",
  "This saved record does not hold a readable liquidity measurement, so it cannot say whether liquidity was measured or what the gate found.":
    "Bản ghi đã lưu này không có số đo thanh khoản đọc được, nên không cho biết thanh khoản đã được đo chưa hay bước kiểm tra thấy gì.",

  // The data's health.
  "Live data": "Dữ liệu thật",
  "Not live data": "Không phải dữ liệu thật",
  "Live data.": "Dữ liệu thật.",
  "Demo data: not a live market view.": "Dữ liệu thử: không phải giá thật.",
  "Live data, degraded.": "Dữ liệu thật nhưng yếu.",
  "Data unavailable.": "Không có dữ liệu.",
  "The configured primary venue failed; another venue served this data.":
    "Sàn chính không dùng được; dữ liệu lấy từ sàn khác.",
  "The venues disagree beyond tolerance; one venue served this data.":
    "Hai sàn báo giá lệch nhau quá mức cho phép; dữ liệu lấy từ một sàn.",
  "No venue produced valid data for an assessment.":
    "Không sàn nào trả dữ liệu dùng được để đánh giá.",
  "The inputs are not sufficient for an assessment.": "Dữ liệu đầu vào chưa đủ để đánh giá.",

  // Saving.
  "Storage available": "Nơi lưu trữ đang hoạt động",
  "No storage configured — analyses are kept only until the server restarts":
    "Chưa cài nơi lưu trữ: các lần phân tích chỉ được giữ tới khi app khởi động lại",
  "Storage unavailable when requested — this analysis may not be kept in Recent Analysis history":
    "Lúc phân tích, nơi lưu trữ không hoạt động: lần này có thể không được giữ trong Lịch sử",
  "Storage status unknown": "Chưa biết nơi lưu trữ có hoạt động không",
  "Saved to Recent Analysis history": "Đã lưu vào Lịch sử",
  "Saving… not yet confirmed": "Đang lưu, chưa xác nhận",
  "Save not confirmed: this analysis may be missing from Recent Analysis history after a restart":
    "CHƯA XÁC NHẬN ĐÃ LƯU: lần phân tích này có thể mất khỏi Lịch sử sau khi app khởi động lại",
  "Not retained: no storage is configured": "Không lưu: chưa cài nơi lưu trữ",
  "Storage when requested": "Nơi lưu trữ lúc phân tích",

  // The descriptive reference of the nine named cells.
  "Descriptive reference": "Số tham khảo từ quá khứ (chỉ mô tả)",
  "Historical-frequency reference · Descriptive estimate — not validated.":
    "Số tham khảo theo tần suất quá khứ · Chỉ mô tả, chưa được kiểm chứng (not validated).",
  "Historical-frequency reference — descriptive estimate, not validated.":
    "Số tham khảo theo tần suất quá khứ: chỉ mô tả, chưa được kiểm chứng (not validated).",
  "Symmetric by design — no directional signal.":
    "Lên và xuống luôn bằng nhau theo cách tính: không có tín hiệu về hướng giá.",
  "Outcomes overlap: each shares half its horizon with the next.":
    "Các kết quả chồng lên nhau: mỗi kết quả dùng chung nửa kỳ hạn với kết quả kế tiếp.",
  "Not a validated forecast and not a prediction interval. Not recorded for scoring.":
    "Không phải dự báo đã được kiểm chứng và không phải khoảng dự đoán. Không được ghi lại để chấm điểm.",
  "Extended horizon: not modelled.": "Kỳ hạn dài hơn: không tính.",
  "Recent Analysis keeps this reference only in the app's current session memory; it may disappear after eviction or restart, and it is not recorded for forecast evaluation.":
    "Mục Lịch sử chỉ giữ số tham khảo này trong bộ nhớ của phiên app đang chạy; nó có thể mất khi bộ nhớ đầy hoặc app khởi động lại, và không được ghi lại để đánh giá dự báo.",
  "Saved as an analysis run. Available in Recent Analysis while retained in the app's current session memory; it may disappear after eviction or restart, and it is not recorded for forecast evaluation.":
    "Đã lưu như một lần phân tích. Xem được trong mục Lịch sử khi còn trong bộ nhớ của phiên app đang chạy; nó có thể mất khi bộ nhớ đầy hoặc app khởi động lại, và không được ghi lại để đánh giá dự báo.",
  "Available only for BTC/USDT, ETH/USDT and SOL/USDT on Binance at 15m, 1H and 4H.":
    "Chỉ có cho BTC/USDT, ETH/USDT và SOL/USDT trên Binance ở khung 15m, 1H và 4H.",
  "In band is the share of recent matured six-bar outcomes on this market whose close ended inside today's decision band; Up and Down split the rest equally. Symmetric by design — no directional signal. The outcomes overlap. A descriptive historical frequency: not a validated forecast, not a prediction interval, not expected return, and not a trade recommendation.":
    "Gần như đứng yên là tỉ lệ các kết quả sáu cây nến gần đây, đã đủ kỳ hạn, của coin này có giá đóng nằm trong khoảng ± của hôm nay; lên và xuống chia đều phần còn lại. Luôn bằng nhau theo cách tính: không có tín hiệu về hướng giá. Các kết quả chồng lên nhau. Đây là tần suất trong quá khứ, chỉ mô tả: không phải dự báo đã được kiểm chứng, không phải khoảng dự đoán, không phải mức lời mong đợi và không phải khuyến nghị giao dịch.",
  "These percentages are a descriptive historical frequency; they are not recorded for scoring and make no forecast-quality claim.":
    "Các phần trăm này là tần suất trong quá khứ, chỉ mô tả; chúng không được ghi lại để chấm điểm và không khẳng định gì về chất lượng dự báo.",

  // Headings of the detail.
  "Decision view": "Kết luận của app",
  "Saved analysis": "Lần phân tích đã lưu",
  Decision: "Các bước kiểm tra",
  "Detail Analysis": "Chi tiết",
  "Detail Analysis is unavailable for this result.": "Không có phần chi tiết cho kết quả này.",
  Overview: "Tổng quan",
  Gates: "Bước kiểm tra bắt buộc",
  "Market Data Quality": "Chất lượng dữ liệu thị trường",
  "Provider State": "Tình trạng các sàn",
  "Market Data v2 / Provider Observability": "Theo dõi dữ liệu từ các sàn",
  "Quant Signals": "Số liệu tính toán",
  "News Add-on": "Phần tin tức",
  "News Authority / Macro & Micro Context": "Nguồn tin và bối cảnh",
  "Debug / Raw JSON": "Dữ liệu gốc (JSON)",
  "Download JSON": "Tải dữ liệu gốc (JSON)",
  Symbol: "Coin",
  Timeframe: "Khung giờ",
  Horizon: "Kỳ hạn",
  "Analysis mode": "Cách phân tích",
  Mode: "Cách phân tích",
  Score: "Điểm",
  "As of (Vietnam)": "Lúc phân tích (giờ Việt Nam)",
  "As of UTC": "Lúc phân tích (giờ quốc tế UTC)",
  "Run ID": "Mã lần phân tích",
  "Data source": "Nguồn dữ liệu",
  Status: "Tình trạng",
  State: "Tình trạng",
  Reason: "Lý do",
  Warnings: "Cảnh báo kỹ thuật",
  Failures: "Lỗi của sàn",
  "Single-provider live data; cross-provider confirmation unavailable.":
    "Dữ liệu thật từ một sàn; không đối chiếu được với sàn khác.",
  "Latest age seconds": "Tuổi của nến mới nhất (giây)",
  "Active provider": "Sàn đang dùng",
  "Cross-provider state": "Đối chiếu giữa các sàn",
  "Fallback to single provider": "Chỉ còn dùng một sàn",
  "Disagreement bps": "Độ lệch giá giữa các sàn (bps)",
  "Symbol availability": "Coin có trên các sàn",
  "Influence mode": "Mức ảnh hưởng",
  Influence: "Ảnh hưởng",
  "0.0 advisory display only": "0.0: chỉ để xem, không ảnh hưởng tới kết quả",
  "Provider status": "Tình trạng nguồn tin",
  "News analysis disabled for this run.": "Lần phân tích này không đọc tin tức.",
  METRICS_ONLY: "Không đọc tin tức",
  NEWS_ADDON: "Có đọc tin tức",

  // The checks, one by one.
  "Actionability stack": "Từng bước kiểm tra",
  "Actionability detail unavailable.": "Không có phần chi tiết của các bước kiểm tra.",
  PASS: "ĐẠT",
  BLOCK: "CHẶN",
  WARN: "LƯU Ý",
  INFO: "THÔNG TIN",
  UNKNOWN: "CHƯA RÕ",
  Check: "Bước kiểm tra",
  "Data quality": "Chất lượng dữ liệu",
  "Provider coherence": "Các sàn có khớp nhau không",
  "Sufficient history": "Đủ dữ liệu quá khứ",
  "Hard gates": "Các bước kiểm tra bắt buộc",
  "Hard gates are clear.": "Không có bước kiểm tra bắt buộc nào đang chặn.",
  "Tail risk": "Nguy cơ biến động cực mạnh",
  "The existing gate result reports a tail-risk breach.":
    "Kết quả kiểm tra cho thấy nguy cơ biến động cực mạnh vượt mức cho phép.",
  "Liquidity and execution": "Thanh khoản và khớp lệnh",
  "Directional edge": "Chênh lệch giữa lên và xuống",
  "Multi-timeframe alignment": "Các khung giờ có cùng chiều không",
  "Regime context": "Trạng thái thị trường",
  "Entry quality": "Chất lượng điểm vào",
  "Numeric entry quality is disabled in UI-D1.1.": "App không chấm điểm vào lệnh.",
  "Calibration reliability": "Độ tin cậy của hiệu chuẩn",
  "Calibration reliability: Not applicable to this descriptive reference.":
    "Độ tin cậy của hiệu chuẩn: không áp dụng cho số tham khảo này.",

  // How the percentages read.
  "Probability interpretation": "Cách đọc các phần trăm",
  "Informational only": "Chỉ để tham khảo",
  UP_LEAN: "Nghiêng về lên",
  DOWN_LEAN: "Nghiêng về xuống",
  BALANCED: "Cân bằng",
  "The heuristic probability leans upward, but it is context rather than an action.":
    "Số ước chừng nghiêng về lên, nhưng đó chỉ là thông tin tham khảo, không phải việc cần làm.",
  "The heuristic probability leans downward, but it is context rather than an action.":
    "Số ước chừng nghiêng về xuống, nhưng đó chỉ là thông tin tham khảo, không phải việc cần làm.",
  "The heuristic probability has no directional lean.":
    "Số ước chừng không nghiêng về hướng nào.",
  "Directional probability values are unavailable for interpretation.":
    "Không có xác suất về hướng giá để diễn giải.",
  "Reliability is not measured from sufficient resolved samples; treat probability as informational only.":
    "Chưa đủ kết quả đã chấm điểm để đo độ tin cậy; chỉ xem các phần trăm như thông tin tham khảo.",
  "Reliability is measured in the supplied payload; probability remains non-executable.":
    "Độ tin cậy đã được đo; các phần trăm vẫn không phải căn cứ để đặt lệnh.",
  Up: "Lên",
  Down: "Xuống",
  "In band": "Gần như đứng yên",
  "Up + Down (outside the band)": "Lên + xuống (ngoài khoảng ±)",
  "Directional balance": "Tỉ lệ lên trong phần lên + xuống",
  "Advanced probability": "Xem các phần trăm",
  "Advanced heuristic probability": "Xem các phần trăm ước chừng",
  "Timeframe role": "Vai trò của khung giờ",
  Tactical: "Khung ngắn hạn",
  "Raw probability secondary": "Các phần trăm chỉ là phần phụ",
  Interpretation: "Cách đọc",
  "Model readiness": "Mức sẵn sàng của công thức",
  Source: "Nguồn",
  Gate: "Bước kiểm tra",
  "multi-bar horizon": "kỳ hạn nhiều cây nến",
  TACTICAL_TIMING: "Xem thời điểm trong ngắn hạn",
  TACTICAL_SWING_BRIDGE: "Nối ngắn hạn với vài ngày",
  SETUP_QUALITY: "Xem điều kiện ở khung chính",
  SWING_CONTEXT: "Bối cảnh vài ngày",
  REGIME_CONTEXT: "Bối cảnh nhiều tuần",
  MACRO_BACKDROP: "Bối cảnh nhiều tháng",
  "tactical timing": "xem thời điểm trong ngắn hạn",
  "tactical swing bridge": "nối ngắn hạn với vài ngày",
  "setup quality": "xem điều kiện ở khung chính",
  "swing context": "bối cảnh vài ngày",
  "regime context": "bối cảnh nhiều tuần",
  "macro backdrop": "bối cảnh nhiều tháng",
  "unspecified context": "bối cảnh chung",

  // How good the formula is.
  "Model Quality": "Chất lượng của công thức",
  "Current status": "Tình trạng hiện tại",
  "Calibration status": "Tình trạng hiệu chuẩn",
  "Reliability status": "Tình trạng độ tin cậy",
  "Reliability available": "Đã đo được độ tin cậy",
  "Not measured yet": "Chưa đo",
  "Model quality: not measured yet.": "Chất lượng của công thức: chưa đo.",
  "Probabilities remain heuristic until enough resolved samples exist; they do not establish realized outcomes or profitability evidence.":
    "Các phần trăm vẫn chỉ là số ước chừng cho tới khi có đủ kết quả đã chấm điểm; chúng không chứng minh kết quả thật hay việc có lãi.",
  "Probabilities are heuristic until enough resolved samples exist.":
    "Các phần trăm chỉ là số ước chừng cho tới khi có đủ kết quả đã chấm điểm.",
  "Measured reliability is diagnostic and does not establish profitability.":
    "Độ tin cậy đã đo chỉ để chẩn đoán, không chứng minh là có lãi.",
  "Historical outcome-rate metric: Not established.":
    "Tỉ lệ đúng trong quá khứ: chưa xác lập được.",
  "This summary lists no calibration metric: measured calibration begins once the sample gate is met.":
    "Phần này chưa có số đo hiệu chuẩn nào: chỉ bắt đầu đo khi đủ số kết quả tối thiểu.",
  "Keep collecting samples; this is not reliability evidence and not profitability evidence.":
    "Vẫn đang gom thêm kết quả; đây không phải bằng chứng về độ tin cậy và không phải bằng chứng là có lãi.",
  "Live calibration diagnostics": "Số đo chất lượng đang theo dõi",
  "Read-only diagnostic": "Chỉ để xem",
  "Loading calibration diagnostics…": "Đang tải số đo chất lượng…",
  "Calibration diagnostics unavailable.": "Không có số đo chất lượng.",
  "Calibration diagnostics unavailable. Keep using heuristic status.":
    "Không có số đo chất lượng. Vẫn xem công thức là ước chừng.",
  "Calibration report unavailable. Keep using heuristic status only.":
    "Không có báo cáo hiệu chuẩn. Vẫn chỉ xem công thức là ước chừng.",
  "Per-timeframe calibration diagnostics": "Số đo chất lượng theo từng khung giờ",
  "Early diagnostic only — not accuracy, not profitability evidence, not trade EV.":
    "Chỉ là số đo sớm: không phải độ chính xác, không phải bằng chứng là có lãi, không phải mức lời mong đợi.",
  "Early diagnostic only; not accuracy, not profitability evidence, and not trade EV.":
    "Chỉ là số đo sớm: không phải độ chính xác, không phải bằng chứng là có lãi, không phải mức lời mong đợi.",
  "Diagnostic only — not profitability evidence, not trade EV.":
    "Chỉ để chẩn đoán: không phải bằng chứng là có lãi, không phải mức lời mong đợi.",
  "No samples": "Chưa có kết quả nào",
  "Insufficient sample": "Chưa đủ kết quả",
  "Warming up": "Đang gom kết quả",
  "Preliminary measured": "Đã đo sơ bộ",
  Measured: "Đã đo",
  "No resolved samples yet.": "Chưa có kết quả nào được chấm điểm.",
  "Early diagnostic — too few resolved samples to establish reliability.":
    "Số đo sớm: quá ít kết quả đã chấm điểm để xác lập độ tin cậy.",
  "Early diagnostic — reliability not established.":
    "Số đo sớm: chưa xác lập được độ tin cậy.",
  "Preliminary diagnostic — reliability remains limited.":
    "Số đo sơ bộ: độ tin cậy còn hạn chế.",
  "Measured calibration diagnostic — not a guarantee.": "Đã đo hiệu chuẩn: không phải bảo đảm.",
  "Calibration status unavailable.": "Không có tình trạng hiệu chuẩn.",
  "Timeframe unavailable": "Không rõ khung giờ",
  "Resolved sample count": "Số kết quả đã chấm điểm",
  "Valid resolved samples": "Số kết quả hợp lệ",
  "Sample gate": "Mức đủ kết quả",
  "Brier score": "Điểm Brier",
  "Log loss": "Log loss",
  "Top-label hit rate": "Tỉ lệ nhãn cao nhất trùng kết quả",
  "Top-label hit rate (diagnostic)": "Tỉ lệ nhãn cao nhất trùng kết quả (chỉ để chẩn đoán)",
  Outcomes: "Kết quả",
  "Version mix warning": "Có trộn nhiều phiên bản",
  "Version context": "Các phiên bản",
  "Model versions": "Phiên bản công thức",
  "Methodology versions": "Phiên bản cách tính",
  "How to read model quality": "Cách đọc phần chất lượng",
  "Heuristic probability": "Phần trăm ước chừng",
  "An early estimate produced before measured calibration is established.":
    "Số ước lượng sớm, có trước khi đo được hiệu chuẩn.",
  "Too few resolved outcomes are available for a stable quality assessment.":
    "Có quá ít kết quả đã chấm điểm để đánh giá chất lượng một cách ổn định.",
  "Measured calibration": "Hiệu chuẩn đã đo",
  "A comparison between forecast probabilities and resolved outcomes after the sample gate is met.":
    "So các phần trăm dự báo với kết quả đã chấm điểm, sau khi đủ số kết quả tối thiểu.",
  "Average squared probability error; interpret only with a comparable resolved sample.":
    "Sai số bình phương trung bình của các phần trăm; chỉ có nghĩa khi so trên cùng loại kết quả đã chấm điểm.",
  "A probability error measure that weighs confidently wrong forecasts more heavily.":
    "Thước đo sai số phạt nặng hơn các lần quá tự tin mà sai.",
  "How often the highest-probability label matched the resolved outcome; it is not a complete quality measure.":
    "Tỉ lệ số lần nhãn có phần trăm cao nhất trùng với kết quả; chưa phải thước đo đầy đủ về chất lượng.",
  "Why correctness alone is incomplete": "Vì sao chỉ nhìn tỉ lệ đúng là chưa đủ",
  "Probability quality also depends on calibration, sample size, outcome mix, and evaluation context.":
    "Chất lượng còn tùy vào hiệu chuẩn, số kết quả, tỉ lệ các loại kết quả và cách đánh giá.",
  "Why this is not profitability evidence": "Vì sao đây không phải bằng chứng là có lãi",
  "Forecast diagnostics do not include execution costs, sizing, or realized returns.":
    "Các số đo dự báo không tính chi phí mua bán, số tiền đặt hay lời lỗ thật.",
  INSUFFICIENT_SAMPLE: "Chưa đủ kết quả",
  INSUFFICIENT_EVIDENCE: "Chưa đủ bằng chứng",
  NO_DEMONSTRATED_SKILL: "Chưa chứng minh được khả năng đoán",
  SKILL_DEMONSTRATED: "Đã chứng minh được khả năng đoán",
  MEASURED: "Đã đo",

  // The page's own words.
  Ready: "Đã đăng nhập",
  Locked: "Chưa đăng nhập",
  "Log out failed — you are still signed in.": "Đăng xuất không thành công, bạn vẫn đang đăng nhập.",
  "Your session expired. Please sign in again.": "Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.",
  Loading: "Đang tải",
  Error: "Lỗi",
  "Analysis failed.": "Phân tích không thành công.",
  "Request failed": "Yêu cầu không thành công",
  "Response was not valid JSON.": "App trả lời sai định dạng. Hãy thử lại.",
  "Time unavailable": "Không rõ giờ",
  "All symbols": "Tất cả coin",
  "All timeframes": "Tất cả khung giờ",
  "All modes": "Có và không đọc tin tức",
  "Symbol unavailable": "Không rõ coin",
  "Mode unavailable": "Không rõ cách phân tích",
  "Full breakdown not available after restart.":
    "Không còn phần chi tiết sau khi app khởi động lại.",
  "Loading recent analyses…": "Đang tải lịch sử…",
  "Recent analyses not loaded yet.": "Chưa tải lịch sử.",
  "No recent analyses yet.": "Chưa có lần phân tích nào.",
  "No recent analyses match the selected filters.":
    "Không có lần phân tích nào khớp với bộ lọc.",
  "History is not durable right now.": "Chưa đọc được lịch sử đã lưu; đang hiện các lần phân tích từ khi app khởi động.",
  "Watchlist persistence: OK": "Danh sách theo dõi đã được lưu.",
  "No symbols yet.": "Chưa có coin nào.",
  Remove: "Bỏ",
  "No recent analysis found.": "Chưa có lần phân tích nào gần đây.",
  "Watchlist unavailable": "Không tải được danh sách theo dõi",

  // Errors: the page's own sentences.
  "Access code not accepted. Check the code and try again.":
    "Mã vào app không đúng. Hãy kiểm tra rồi thử lại.",
  "Too many login attempts.": "Đăng nhập sai quá nhiều lần.",
  "The access code was not accepted. Check the entry and try again.":
    "Mã vào app không được chấp nhận. Hãy kiểm tra rồi thử lại.",
  "Unable to reach the service. Check your connection and try again.":
    "Không kết nối được với app. Hãy kiểm tra mạng rồi thử lại.",
  "Login is temporarily unavailable. Try again shortly.":
    "Tạm thời chưa đăng nhập được. Hãy thử lại sau ít phút.",
  "Your session is not authorized. Sign in and try the watchlist change again.":
    "Bạn chưa đăng nhập. Hãy đăng nhập rồi thử lại.",
  "The watchlist change was not accepted. Check the entry and try again.":
    "Thay đổi không được chấp nhận. Hãy kiểm tra tên coin rồi thử lại.",
  "Too many watchlist changes were requested. Wait a moment and try again.":
    "Bạn thay đổi quá nhanh. Hãy đợi một lát rồi thử lại.",
  "The watchlist change could not be saved. Try again shortly.":
    "Chưa lưu được thay đổi. Hãy thử lại sau ít phút.",

  // Errors: the backend's sentences.
  "Invalid access code.": "Mã vào app không đúng.",
  "Too many attempts.": "Bạn thử quá nhiều lần.",
  "Valid session is required.": "Bạn cần đăng nhập lại.",
  "Session expired.": "Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.",
  "Session revoked.": "Phiên đăng nhập đã bị đóng. Hãy đăng nhập lại.",
  "Session signing key is not configured.": "App chưa được cài đủ để đăng nhập. Báo Claude.",
  "Dev Mode is disabled.": "Phần kỹ thuật đang tắt.",
  "Dev Mode re-auth is required.": "Cần nhập lại mã của phần kỹ thuật.",
  "Invalid Dev Mode code.": "Mã của phần kỹ thuật không đúng.",
  "Invalid or unsupported symbol.":
    "Không nhận ra coin này. Hãy nhập tên coin như STRK hoặc STRK/USDT.",
  "Unsupported spot USDT symbol.":
    "Không có coin này trong danh sách giao dịch với USDT của Binance và OKX.",
  "Unsupported asset class.": "App không hỗ trợ loại tài sản này.",
  "CRYPTO_PERP requires explicit derivatives enablement.": "App không hỗ trợ hợp đồng tương lai.",
  "Unsupported timeframe.": "App không hỗ trợ khung giờ này.",
  "Watchlist limit is 20 symbols.": "Danh sách theo dõi tối đa 20 coin.",
  "Run not found.": "Không tìm thấy lần phân tích này.",
  "Batch item failed.": "Không phân tích được coin này.",
  "Unexpected backend failure.":
    "App gặp lỗi bất ngờ. Hãy thử lại; nếu vẫn lỗi thì báo Claude.",
  "Cross-site request refused.": "App từ chối yêu cầu đến từ trang khác.",
  "Request body is too large.": "Nội dung gửi quá dài.",
  "Methodology version must be a non-empty string.": "Thiếu phiên bản cách tính.",
  "Unsupported methodology version.": "App không hỗ trợ phiên bản cách tính này.",
  "Unsupported derivatives methodology version.":
    "App không hỗ trợ phiên bản cách tính này cho hợp đồng tương lai.",
  "Deterministic cadence identity requires a validated fully closed candle.":
    "Cần một cây nến đã đóng và đã kiểm tra.",
  "OOS pair snapshot does not match the requested market and timeframe.":
    "Dữ liệu đối chiếu không khớp với coin và khung giờ được yêu cầu.",
  "No configured live public providers are available.":
    "Không có sàn nào sẵn sàng trả dữ liệu. Hãy thử lại sau ít phút.",
  "No live public provider produced valid data.":
    "Không sàn nào trả dữ liệu dùng được cho coin và khung giờ này. Hãy thử lại sau ít phút; coin mới niêm yết có thể chưa đủ dữ liệu quá khứ.",
  "Live public providers disagree beyond tolerance.":
    "Các sàn báo giá lệch nhau quá mức cho phép.",
  "Cross-provider confirmation required but unavailable.":
    "Cần đối chiếu giữa hai sàn nhưng lúc này không đối chiếu được.",
  "Cross-provider confirmation required but symbol is available on only one provider.":
    "Cần đối chiếu giữa hai sàn nhưng coin này chỉ có trên một sàn.",
};

const VI_SOURCES = {
  CROSS_PROVIDER: "Binance và OKX",
  BINANCE_PUBLIC: "Binance",
  OKX_PUBLIC: "OKX",
  FIXTURE_DEMO: "Dữ liệu thử",
};
const VI_STORAGE = {
  "Storage available": "đang hoạt động",
  "Storage status unknown": "chưa rõ",
  "No storage configured — analyses are kept only until the server restarts":
    "chưa cài, các lần phân tích chỉ được giữ tới khi app khởi động lại",
  "Storage unavailable when requested — this analysis may not be kept in Recent Analysis history":
    "không hoạt động, lần phân tích này có thể không được giữ trong Lịch sử",
};
const VI_UNITS = { m: "phút", H: "giờ", D: "ngày", W: "tuần", M: "tháng" };
const viSpan = (count, unit) => `${count} ${VI_UNITS[unit]}`;
// The decimal mark as Vietnamese writes it. The digits stay.
const viPercent = (text) => text.replace(".", ",");
// The "OK" of a measurement says that it could be taken, not that its answer is good.
const viMeasured = (text) => (text === "OK" ? "đã đo được" : viPart(text));
const viPart = (text) => vietnameseText(text) ?? text;
const viList = (text) => text.split("; ").map(viPart).join("; ");
const VI_EVIDENCE_GATE =
  "Kiểm tra bằng chứng: chưa xác lập được khả năng đoán hướng giá cho công thức và khung giờ này.";
const VI_REFERENCE_GATE =
  "Kiểm tra bằng chứng: chưa kiểm chứng khả năng dự đoán của số tham khảo này.";
const VI_NO_RISK_GATE =
  " Không có cảnh báo rủi ro nào đang bật, nhưng điều đó không có nghĩa là an toàn.";

// Texts that carry a value, or several texts in one. The first pattern that matches is used.
const VI_PATTERNS = [
  // 2026-12-29 01:00:00 (UTC+07), the page's own Vietnam time.
  [
    /^(\d{4})-(\d{2})-(\d{2}) (\d{2}:\d{2}:\d{2}) \(UTC\+07\)$/,
    (m) => `${m[4]} ngày ${m[3]}/${m[2]}/${m[1]}`,
  ],
  [/^(\d+)([mHDWM]) setup$/, (m) => `khung ${m[1]}${m[2]} (${viSpan(m[1], m[2])})`],
  [/^~(\d+)([mHDWM]) horizon$/, (m) => `khoảng ${viSpan(m[1], m[2])}`],
  [
    /^([A-Z0-9]+\/USDT) · (\d+)([mHDWM]) setup \/ ~(\d+)([mHDWM]) horizon$/,
    (m) => `${m[1]} · khung ${viSpan(m[2], m[3])}, kỳ hạn khoảng ${viSpan(m[4], m[5])}`,
  ],
  [/^([A-Z0-9]+\/USDT) · cross-checked venues$/, (m) => `${m[1]} · đã đối chiếu các sàn`],
  [/^-?\d+\.\d+%$/, (m) => viPercent(m[0])],
  [
    /^([\d.]+%) \(band ±([\d.]+%)\)$/,
    (m) => `${viPercent(m[1])} (khoảng ±${viPercent(m[2])})`,
  ],
  [/^(\d+) items?$/, (m) => `${m[1]} mục`],

  // The data line of the view: "OK: Live data. Latest candle 12s old."
  [
    /^(OK|DEMO|DEGRADED|UNAVAILABLE): (.+?)( Latest candle (\d+)s old\.)?$/,
    (m) => {
      const words = m[2].match(/[^.]+\./g) || [m[2]];
      const said = words.map((part) => viPart(part.trim())).join(" ");
      return m[4] === undefined ? said : `${said} Nến mới nhất đóng cách lúc phân tích ${m[4]} giây.`;
    },
  ],
  // Warnings of the exchanges' comparison, as the technical part lists them.
  [
    /^Single-provider live data; cross-provider confirmation unavailable\.(?:, Single-provider live data; cross-provider confirmation unavailable\.)+$/,
    () => viPart("Single-provider live data; cross-provider confirmation unavailable."),
  ],
  [
    /^DATA_CONFLICT: Provider price conflict\.(?:; disagreement_bps=([\d.]+))?(?:; aligned_close_time_utc=(\S+?))?(?:; using (\w+) public live data because cross-provider confirmation is optional\.)?$/,
    (m) => {
      const facts = [
        ...(m[1] ? [`độ lệch ${m[1]} bps`] : []),
        ...(m[2] ? [`cây nến đóng lúc ${m[2]}`] : []),
      ];
      return `Các sàn báo giá lệch nhau quá mức cho phép${facts.length ? ` (${facts.join("; ")})` : ""}.${m[3] ? ` App dùng giá của ${m[3]}, vì việc đối chiếu giữa các sàn là tùy chọn.` : ""}`;
    },
  ],
  [/^Decision view: (.+)$/, (m) => `Kết luận của app: ${viPart(m[1])}`],
  [
    /^(CROSS_PROVIDER|BINANCE_PUBLIC|OKX_PUBLIC|FIXTURE_DEMO)( · Not live data)?$/,
    (m) => `${VI_SOURCES[m[1]]}${m[2] ? ` · ${viPart("Not live data")}` : ""}`,
  ],

  // Evidence: "INSUFFICIENT_EVIDENCE · 0 resolved outcomes · INSUFFICIENT_SAMPLE"
  [
    /^([A-Z_]+) · (\d+) resolved outcomes?(?: · ([A-Z_]+))?$/,
    (m) =>
      [viPart(m[1]), `${m[2]} kết quả đã chấm điểm`, ...(m[3] ? [viPart(m[3])] : [])].join(" · "),
  ],
  [
    /^The model has not been evaluated on this timeframe because fewer than (\d+) resolved outcomes are available\. Reported resolved outcomes: (\w+)\.$/,
    (m) =>
      `Công thức chưa được đánh giá ở khung giờ này vì có ít hơn ${m[1]} kết quả đã chấm điểm. Số kết quả đã báo: ${m[2] === "unavailable" ? "không có" : m[2]}.`,
  ],
  [
    /^On (\d+|an unavailable number of) resolved outcomes, the observed directional accuracy did not clear the required evidence threshold — it was not strong enough to rule out chance\.(?: The accuracy observed on these outcomes was ([\d.]+%)\.)? The true directional accuracy is unknown: this is not a finding that it is at or below 50%\.$/,
    (m) =>
      `Trên ${/^\d/.test(m[1]) ? m[1] : "một số không rõ"} kết quả đã chấm điểm, tỉ lệ đoán đúng hướng chưa vượt mức bằng chứng yêu cầu: chưa đủ mạnh để loại trừ may rủi.${m[2] ? ` Tỉ lệ đúng thấy được trên các kết quả này là ${viPercent(m[2])}.` : ""} Chưa biết tỉ lệ đúng thật: đây không phải kết luận rằng nó bằng hoặc dưới 50%.`,
  ],

  // The gates' summary: each kind that is active, then the evidence gate.
  [
    /^((?:A risk gate is active: .+?\. ?)?(?:A system or data gate is active: .+?\. ?)?(?:The liquidity gate is active: this saved record does not hold a readable liquidity measurement\. ?)?)((?:The evidence gate is active too|Evidence gate): (?:directional skill is not established for this model and timeframe|predictive performance has not been validated for this reference)\.)?( No risk gate is active\.)?$/,
    (m) => {
      if (!m[1] && !m[2]) return null;
      const said = [];
      const risk = m[1].match(/A risk gate is active: (.+?)\.(?: |$)/);
      const other = m[1].match(/A system or data gate is active: (.+?)\.(?: |$)/);
      if (risk) said.push(`Cảnh báo rủi ro đang bật: ${viList(risk[1])}.`);
      if (other) said.push(`Kiểm tra hệ thống hoặc dữ liệu đang chặn: ${viList(other[1])}.`);
      if (m[1].includes("The liquidity gate is active")) {
        said.push(
          viPart(
            "The liquidity gate is active: this saved record does not hold a readable liquidity measurement.",
          ),
        );
      }
      if (m[2]) said.push(m[2].includes("predictive") ? VI_REFERENCE_GATE : VI_EVIDENCE_GATE);
      return said.join(" ") + (m[3] ? VI_NO_RISK_GATE : "");
    },
  ],
  [
    /^The risk gates? \((.+)\) (?:is a finding|are findings) about market conditions or execution\. (?:It is|They are) analysis only, not an instruction\.$/,
    (m) =>
      `Cảnh báo rủi ro (${viList(m[1])}) là nhận định về thị trường hoặc chi phí mua bán. Chỉ để phân tích, không phải lệnh.`,
  ],
  // One active gate: "headline: detail".
  [
    /^(Evidence gate|Safety shutdown is active|Protective mode is active|A required data provider is degraded|Required evidence is unavailable|Liquidity is not viable|Extreme-move risk is too high|Execution cost is too high|Liquidity could not be measured|Liquidity gate|Directional evidence under review): (.+)$/,
    (m) => {
      const detail = vietnameseText(m[2]);
      return detail === null ? null : `${viPart(m[1])}: ${detail}`;
    },
  ],
  // The gates a check names: "Execution cost is too high; Liquidity is not viable."
  [
    /^((?:Execution cost is too high|Liquidity is not viable|Liquidity could not be measured)(?:; (?:Execution cost is too high|Liquidity is not viable|Liquidity could not be measured))*)\.$/,
    (m) => `${viList(m[1])}.`,
  ],

  [/^([A-Z_]+) \(not forced by a risk gate\)$/, (m) => `${m[1]} (không phải do cảnh báo rủi ro)`],

  // The checks' sentences that carry a status.
  [/^Data quality status is (\S+)\.$/, (m) => `Tình trạng dữ liệu: ${m[1] === "OK" ? "tốt" : viPart(m[1])}.`],
  [
    /^Provider status is (\S+); cross-provider state is (\S+)\.$/,
    (m) => `Tình trạng sàn: ${viPart(m[1])}; đối chiếu giữa các sàn: ${m[2]}.`,
  ],
  [/^History sufficiency is (\S+)\.$/, (m) => `Mức đủ dữ liệu quá khứ: ${m[1]}.`],
  [/^Tail-risk status is (\S+)\.$/, (m) => `Phép đo biến động cực mạnh: ${viMeasured(m[1])}.`],
  [
    /^Liquidity is (\S+); execution realism is (\S+)\.$/,
    (m) => `Phép đo thanh khoản: ${viMeasured(m[1])}; phép tính khớp lệnh: ${viMeasured(m[2])}.`,
  ],
  [/^Existing trend label is (\S+)\.$/, (m) => `Nhãn xu hướng đang có: ${m[1]}.`],
  [/^Existing regime is (\S+)\.$/, (m) => `Trạng thái đang có: ${m[1]}.`],
  [/^Reliability status is (\S+)\.$/, (m) => `Tình trạng độ tin cậy: ${viPart(m[1])}.`],
  [/^Evidence: ([a-z0-9_.]+(?:, [a-zA-Z0-9_.]+)*)$/i, (m) => `Lấy từ: ${m[1]}`],
  [
    /^(\w+) is interpreted as ([a-z ]+); it does not change the underlying probability values\.$/,
    (m) => `Vai trò của khung ${m[1]}: ${viPart(m[2])}; điều này không đổi các phần trăm.`,
  ],
  [
    /^UP (\S+) \/ DOWN (\S+) \/ IN BAND (\S+)$/,
    (m) => `Lên ${m[1]} / xuống ${m[2]} / gần như đứng yên ${m[3]}`,
  ],

  // The descriptive reference's counts.
  [
    /^In band: (\d+) of (\d+) matured six-bar outcomes over the last (\d+) days ended inside today's decision band\.$/,
    (m) =>
      `Gần như đứng yên: trong ${m[3]} ngày qua, ${m[1]} trên ${m[2]} kết quả sáu cây nến đã đủ kỳ hạn có giá nằm trong khoảng ± của hôm nay.`,
  ],
  [
    /^Unavailable for this run \((\w+)\); the percentages shown are the heuristic's\.$/,
    (m) => `Lần này không có (${m[1]}); các phần trăm đang hiện là của công thức ước chừng.`,
  ],

  // The page's own texts that carry a value.
  [
    /^Storage, last checked: (.+)$/,
    (m) => `Nơi lưu trữ, lần kiểm tra gần nhất: ${VI_STORAGE[m[1]] ?? viPart(m[1])}`,
  ],
  [
    /^(\d+) recent (?:analysis|analyses)\.( History is not durable right now\.)?$/,
    (m) =>
      `${m[1]} lần phân tích gần đây.${m[2] ? ` ${viPart("History is not durable right now.")}` : ""}`,
  ],
  // Nothing to show, because the stored history could not be read: that is not an empty history.
  [
    /^No recent analyses yet\. History is not durable right now\.$/,
    () => "Chưa đọc được lịch sử đã lưu. Hãy thử lại sau ít phút.",
  ],
  [
    /^(No recent analyses match the selected filters\.) History is not durable right now\.$/,
    (m) => `${viPart(m[1])} ${viPart("History is not durable right now.")}`,
  ],
  [
    /^Recent analyses could not be loaded: (.+)$/,
    (m) => `Không tải được lịch sử: ${viPart(m[1])}`,
  ],
  [
    /^Watchlist persistence: WRITE FAILED\. (.+)$/,
    (m) => `Chưa lưu được danh sách theo dõi. ${viPart(m[1])}`,
  ],
  [
    /^Watchlist persistence: STATELESS\. Browser fallback is active\.$/,
    () => "Chưa cài nơi lưu trữ: danh sách theo dõi đang giữ trong trình duyệt này.",
  ],
  [
    /^Watchlist persistence: \S+\. Browser fallback is active\.$/,
    () => "Nơi lưu trữ của app không trả lời: danh sách theo dõi đang giữ tạm trong trình duyệt này.",
  ],
  [/^(.+\.) Try again in (\d+) seconds\.$/, (m) => `${viPart(m[1])} Hãy thử lại sau ${m[2]} giây.`],
  [
    /^(.+\.) Wait a moment, then try again\.$/,
    (m) => `${viPart(m[1])} Hãy đợi một lát rồi thử lại.`,
  ],
];
// VI-TABLE-END

// The Vietnamese of a text, with the text's own outer whitespace, or null when the table has none.
function vietnameseText(text) {
  const written = String(text ?? "");
  const known = written.trim();
  if (!known) return null;
  let shown = null;
  if (Object.prototype.hasOwnProperty.call(VI_TEXTS, known)) {
    shown = VI_TEXTS[known];
  } else {
    for (const [pattern, words] of VI_PATTERNS) {
      const match = known.match(pattern);
      if (match) {
        shown = words(match);
        break;
      }
    }
  }
  // A table entry that gives no words is no translation: the text stays, never a blank.
  if (typeof shown !== "string" || !shown.trim()) return null;
  const start = written.indexOf(known);
  return written.slice(0, start) + shown + written.slice(start + known.length);
}

// What is never translated: Dev Mode, raw data, code, and what is marked as a name (a coin can be
// called BLOCK or DATA). In a field a person types in, the content is theirs; its label is not.
const VI_KEPT = "#devPanel, [data-keep-text], pre, script, style";
const VI_TYPED = "textarea, input";
const VI_ATTRIBUTES = ["aria-label", "title", "placeholder"];

function showVietnameseAttributes(element) {
  for (const name of VI_ATTRIBUTES) {
    const written = element.getAttribute(name);
    const shown = written === null ? null : vietnameseText(written);
    if (shown !== null && shown !== written) element.setAttribute(name, shown);
  }
}

// Every text and label under a node (the node itself included), shown in Vietnamese where the
// table has it. Run again over the same node, it changes nothing.
function showVietnamese(root) {
  if (!root) return;
  if (root.nodeType === 3) {
    if (root.parentElement?.closest(`${VI_KEPT}, ${VI_TYPED}`)) return;
    const shown = vietnameseText(root.data);
    if (shown !== null && shown !== root.data) root.data = shown;
    return;
  }
  if (root.nodeType === 1) {
    if (root.closest(VI_KEPT)) return;
    showVietnameseAttributes(root);
  }
  for (const child of [...root.childNodes]) showVietnamese(child);
}

// Whatever the page adds or rewrites is translated here, in one place. A mutation observer runs
// before the browser paints, so the English is never seen.
function watchVietnamese() {
  if (typeof MutationObserver !== "function" || !document.body) return;
  const observer = new MutationObserver((records) => {
    for (const record of records) {
      if (record.type === "characterData") {
        showVietnamese(record.target);
        continue;
      }
      for (const node of record.addedNodes) showVietnamese(node);
      // A label set together with the text (a tooltip, for one) is not a change of its own here.
      if (!record.target.closest(VI_KEPT)) showVietnameseAttributes(record.target);
    }
    // What was written just now is this function's own: it is not read again.
    observer.takeRecords();
  });
  observer.observe(document.body, { childList: true, characterData: true, subtree: true });
}

async function loadBuildFingerprint() {
  const markers = document.querySelectorAll("[data-build-fingerprint]");
  try {
    const response = await fetch("/v1/build-info", {
      cache: "no-store",
      credentials: "include",
    });
    if (!response.ok) {
      throw new Error("Build information request failed.");
    }
    const payload = await response.json();
    if (typeof payload.fingerprint !== "string" || !payload.fingerprint.trim()) {
      throw new Error("Build information fingerprint is unavailable.");
    }
    for (const marker of markers) {
      marker.textContent = payload.fingerprint;
    }
  } catch {
    for (const marker of markers) {
      marker.textContent = "Build fingerprint unavailable";
    }
  }
}

// `storedRecord: true` is for an answer that is a stored record, not a report from storage now:
// the storage status in it is from when the record was made. The header badge is what storage
// said when it was last asked, so such an answer is returned to its caller and not read for it.
async function api(path, options = {}, { storedRecord = false } = {}) {
  let response;
  try {
    response = await fetch(path, {
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    // No answer came: the page's own words, never the browser's ("Failed to fetch"). An error
    // without a status is how every caller knows that the service was not reached.
    throw new Error("Unable to reach the service. Check your connection and try again.");
  }
  let payload;
  try {
    payload = await response.json();
  } catch {
    const error = new Error("Response was not valid JSON.");
    error.status = response.status;
    error.payload = null;
    throw error;
  }
  if (response.ok && !storedRecord) {
    updateStatusFromPayload(payload);
  }
  if (!response.ok) {
    const error = new Error(payload?.detail?.error?.message || "Request failed");
    error.status = response.status;
    error.payload = payload;
    throw error;
  }
  return payload;
}

async function sessionApi(path, options = {}) {
  const generation = sessionGeneration;
  try {
    return await api(path, options);
  } catch (error) {
    if (error?.status === 401) {
      handleSessionExpired(generation);
    }
    throw error;
  }
}

function loginFailureMessage(status, payload) {
  const detail =
    payload && typeof payload === "object" && !Array.isArray(payload) ? payload.detail : null;
  const errorEnvelope =
    detail && typeof detail === "object" && !Array.isArray(detail) ? detail.error : null;
  const backendMessage =
    errorEnvelope &&
    typeof errorEnvelope === "object" &&
    !Array.isArray(errorEnvelope) &&
    typeof errorEnvelope.message === "string" &&
    errorEnvelope.message.trim()
      ? errorEnvelope.message.trim()
      : null;

  if (status === 401) {
    return backendMessage || "Access code not accepted. Check the code and try again.";
  }
  if (status === 429) {
    const retryAfter = errorEnvelope?.retry_after_seconds;
    const baseMessage = backendMessage || "Too many login attempts.";
    if (typeof retryAfter === "number" && Number.isFinite(retryAfter) && retryAfter > 0) {
      return `${baseMessage} Try again in ${retryAfter} seconds.`;
    }
    return `${baseMessage} Wait a moment, then try again.`;
  }
  if (status === 422) {
    return backendMessage || "The access code was not accepted. Check the entry and try again.";
  }
  if (backendMessage) {
    return backendMessage;
  }
  if (typeof status !== "number") {
    return "Unable to reach the service. Check your connection and try again.";
  }
  return "Login is temporarily unavailable. Try again shortly.";
}

// The storage status an answer names: text that is not blank. Anything else names none (null).
function namedStorageStatus(value) {
  return typeof value === "string" && value.trim() ? value : null;
}

// The one place an answer's storage status reaches the header badge: every answered request
// passes here (api), and the badge is written only when the answer names a status.
function updateStatusFromPayload(payload = {}) {
  const status =
    namedStorageStatus(payload.persistence_status) ||
    namedStorageStatus(payload.debug?.persistence_status) ||
    namedStorageStatus(payload.detail_view?.debug_lite?.persistence_status) ||
    namedStorageStatus(payload.system?.persistence_status);
  if (status) {
    updatePersistenceStatus(status);
  }
  if (payload.system?.dev_mode) {
    updateDevModeUx(payload.system.dev_mode);
  }
}

// What storage said when it was asked: a status, never a forecast of whether one analysis is
// saved. That is the analysis's save receipt, and it can say otherwise. PROVISIONAL wording.
function persistenceStatusText(status) {
  return status === "OK"
      ? "Storage available"
      : status === "STATELESS"
        ? "No storage configured — analyses are kept only until the server restarts"
        : status === "UNAVAILABLE"
          ? "Storage unavailable when requested — this analysis may not be kept in Recent Analysis history"
          : "Storage status unknown";
}

function updatePersistenceStatus(status) {
  const safeStatus = status || "UNKNOWN";
  const statusText = persistenceStatusText(safeStatus);
  // What storage said when it was last asked, not whether any one analysis was saved: an
  // analysis's save receipt (its Storage row) can say otherwise. PROVISIONAL wording.
  persistenceStatusBadge.textContent = `Storage, last checked: ${statusText}`;
  persistenceStatusBadge.dataset.persistenceStatus = safeStatus;
  persistenceStatusBadge.classList.remove("status-ok", "status-warn", "status-unknown");
  if (safeStatus === "OK") {
    persistenceStatusBadge.classList.add("status-ok");
  } else if (safeStatus === "STATELESS" || safeStatus === "UNAVAILABLE") {
    persistenceStatusBadge.classList.add("status-warn");
  } else {
    persistenceStatusBadge.classList.add("status-unknown");
  }
}

function updateDevModeUx(devMode = {}) {
  const enabled = devMode.enabled === true;
  const configured = devMode.configured === true;
  const codeInput = document.querySelector("#devCode");
  const submitButton = document.querySelector("#devForm button[type='submit']");
  const loadRunsButton = document.querySelector("#loadRuns");
  if (!enabled) {
    devModeStatus.textContent = "Dev Mode is disabled in this deployment.";
    codeInput.disabled = true;
    submitButton.disabled = true;
    loadRunsButton.disabled = true;
    return;
  }
  if (!configured) {
    devModeStatus.textContent = "Dev Mode is enabled, but no Dev Mode code is configured.";
    codeInput.disabled = true;
    submitButton.disabled = true;
    loadRunsButton.disabled = true;
    return;
  }
  devModeStatus.textContent = "Dev Mode is available. Re-auth to load debug tools.";
  codeInput.disabled = false;
  submitButton.disabled = false;
  loadRunsButton.disabled = false;
}

async function loadSystemStatus() {
  try {
    await sessionApi("/v1/system_status");
    return true;
  } catch {
    updatePersistenceStatus("UNKNOWN");
    return false;
  }
}

function vietnamTimeParts(value) {
  if (value == null || value === "") return null;
  // An instant, never a wall-clock reading: a string must carry Z or an explicit offset (a bare
  // YYYY-MM-DD is UTC by the ISO spec), because `new Date("2026-06-06T18:00:00")` is read in the
  // viewer's own zone and would render hours out beside the UTC value it came from. The patterns
  // live here, not at the top level, so no caller has to assemble a constant to use this.
  const zoned = /(?:Z|[+-]\d{2}:?\d{2})$/;
  const utcDateOnly = /^\d{4}-\d{2}-\d{2}$/;
  if (typeof value === "string" && !zoned.test(value) && !utcDateOnly.test(value)) {
    return null;
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return null;

  const formatter = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Ho_Chi_Minh",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    // h23 alone, and no hour12: with both set an engine may resolve h24, whose hour 24 belongs to
    // the PREVIOUS day — rewriting the hour alone would then be a whole day out.
    hourCycle: "h23",
    timeZoneName: "shortOffset",
  });
  const parts = Object.fromEntries(
    formatter.formatToParts(parsed).map(({ type, value: part }) => [type, part]),
  );
  const offset = parts.timeZoneName.match(/^GMT(?:([+-])(\d{1,2})(?::?(\d{2}))?)?$/);
  const normalizedOffset = offset
    ? offset[1]
      ? `UTC${offset[1]}${offset[2].padStart(2, "0")}${offset[3] ? `:${offset[3]}` : ""}`
      : "UTC"
    : parts.timeZoneName.replace(/^GMT/, "UTC");
  return {
    year: parts.year,
    month: parts.month,
    day: parts.day,
    hour: parts.hour,
    minute: parts.minute,
    second: parts.second,
    offset: normalizedOffset,
  };
}

function formatVietnamTime(value) {
  const parts = vietnamTimeParts(value);
  if (!parts) return String(value ?? "");
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute}:${parts.second} (${parts.offset})`;
}

function formatNumber(value, digits = 2) {
  if (typeof value !== "number" || Number.isNaN(value)) {
    return "n/a";
  }
  return value.toFixed(digits);
}

// A percentage that is there and would round to nothing says so: a spread of "0.00%" was read as
// none at all.
function formatPct(value, digits = 2) {
  const text = formatNumber(value, digits);
  const least = (10 ** -digits).toFixed(digits);
  return value > 0 && Number(text) === 0 ? `chưa tới ${least}%` : `${text}%`;
}

function formatFractionPct(value) {
  if (typeof value !== "number" || Number.isNaN(value)) {
    return "n/a";
  }
  return formatPct(value * 100);
}

function formatValue(value) {
  if (value === null || value === undefined) {
    return "n/a";
  }
  if (typeof value === "number") {
    return Number.isInteger(value) ? String(value) : formatNumber(value, 4);
  }
  if (typeof value === "boolean") {
    return value ? "yes" : "no";
  }
  if (Array.isArray(value)) {
    return value.length ? value.join(", ") : "none";
  }
  if (typeof value === "object") {
    return JSON.stringify(value);
  }
  return String(value);
}

// ---- The parts of the page

function shownTab() {
  return document.querySelector(".tabs [aria-current]")?.dataset.tab;
}

function showTab(name) {
  for (const button of document.querySelectorAll(".tabs button")) {
    if (button.dataset.tab === name) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
    document.querySelector(`#tab-${button.dataset.tab}`).hidden = button.dataset.tab !== name;
  }
  window.scrollTo({ top: 0 });
  if (name === "follow") void loadWatchlist();
  if (name === "history") void loadRecentRuns();
  if (name === "tech") void loadSystemStatus();
}

for (const button of document.querySelectorAll(".tabs button")) {
  button.addEventListener("click", () => showTab(button.dataset.tab));
}

function setAnalysisActive(active) {
  analysisActive = active;
  updateStartButtons();
  // A failed cell can be asked for again only while nothing runs.
  if (board) drawBoard();
}

// One press, one run: while an analysis runs, no button takes another (a double tap on a phone
// would have every coin analysed, and stored, twice).
function updateStartButtons() {
  document.querySelector("#start").disabled = analysisActive || !chosenCoins.length;
  for (const button of document.querySelectorAll("#watchlistList [data-analyses]")) {
    button.disabled = analysisActive;
  }
}

// The same coins again, a while after they were done.
function updateAgainButton() {
  const button = document.querySelector("#again");
  const left = Math.ceil((refreshReadyAt - Date.now()) / 1000);
  button.disabled = analysisActive || !board || left > 0;
  const text = left > 0 ? `Phân tích lại (chờ ${left} giây)` : "Phân tích lại";
  document.querySelector("#againSaid").textContent = text;
  // The same button once more, beside the line that says that the figures are old, and in a detail
  // whose three shares are over.
  for (const here of document.querySelectorAll("#againHere, .again-here")) {
    here.disabled = button.disabled;
    here.textContent = text;
  }
  // On a phone the button is a sign alone.
  button.setAttribute("aria-label", text);
  clearTimeout(refreshTimer);
  refreshTimer = left > 0 ? setTimeout(updateAgainButton, 1000) : null;
}

function startCooldown() {
  refreshReadyAt = Date.now() + refreshCooldownMs;
  updateAgainButton();
}

// The one authoritative view (plan §14.1-§14.3; owner rulings DP-A and DP-F). The backend builds it;
// this only renders its values, in the plan's information order, and recomputes nothing.
const NOT_ASSESSED_TEXT = "Not assessed (the data cannot support an assessment)";
const VENUE_LABELS = { cross_provider: "cross-checked venues" };

// The gates' disposition, labelled by what the view allows (owner ruling 2026-10-06): never a
// market call without an accepted directional permission; with one, the permission is shown, and
// the label stays explicitly non-advisory.
function dispositionLabel(view) {
  return view && view.directional_permission
    ? "Gate disposition (accepted directional permission; not financial advice)"
    : "Gate disposition (not a market call)";
}

// A raw gate token or block code shown outside the decision view says what it is (owner ruling
// S3): the gates' own internal token, not a market call. The value under it is shown as the
// backend gives it. Under an accepted directional permission the label stays non-advisory
// without the words the owner's ruling of 2026-10-06 keeps off a permission's screen.
function gateTokenLabel(name, kind, view) {
  return view && view.directional_permission
    ? `${name} (${kind}; not financial advice)`
    : `${name} (${kind}, not a market call)`;
}

// Under an accepted claim the view states the evidence level, as it states the data's health
// (owner ruling 2026-10-06). Legacy copy written for the uncalibrated heuristic then defers to it:
// a label reads the view's headline, an explanation its detail, and a reading the view already
// states beside it is not repeated. The backend's data (statuses, counts, verdicts), the gates
// and the scenario plan's prerequisites are shown as the backend states them. Without an accepted
// claim every surface reads exactly as before.
function acceptedViewOf(payload) {
  const view = decisionViewOf(payload);
  return view && view.accepted_claim ? view : null;
}

// A status the payload does not carry, under an accepted claim: missing, never "not measured".
const NOT_REPORTED_TEXT = "Not reported";

function decisionViewOf(payload) {
  const view = payload?.decision_view;
  return view && view.schema_version === "decision_view.v2" ? view : null;
}

// The one gate authority (owner ruling AD1=A): a gate view the backend built, for a live analysis
// in its decision view and for a saved run in the view built when it was read back. This only
// renders it.
function gateView(gates) {
  return gates && gates.schema_version === "gate_view.v1" ? gates : null;
}

function gateViewOf(payload) {
  return gateView(decisionViewOf(payload)?.gates);
}

// The view of a saved run (detail/saved_run_view.py): the backend builds it from what the run
// stores when the run is read back, and it travels with the detail, never with the history row.
function savedRunViewOf(detailView) {
  const saved = detailView?.saved_run_view;
  return saved && saved.schema_version === "saved_run_view.v1" ? saved : null;
}

// How a banner, a pill or a status that restates the gate result is styled (owner ruling X2):
// one CSS class, picked from the kinds the backend's gate view names and from nothing else.
// - a risk gate with a measured finding: the risk style;
// - a system or data gate and no risk gate: the safety/data style;
// - anything else: the neutral style. That is the evidence gate alone, a reopened run's liquidity
//   gate whose measurement the record does not hold, a gate result that cannot be read, and an
//   analysis without a view. The neutral style is never the risk one.
// Colour is a signal too, so it is the backend's kinds that choose it. This words nothing and
// changes no token: the text on a banner or a pill is what it was.
const GATE_ALERT_CLASSES = {
  RISK: "gate-alert-risk",
  SYSTEM_OR_DATA: "gate-alert-safety",
  NEUTRAL: "gate-alert-neutral",
};

function gateAlertClass(gates) {
  const kinds = Array.isArray(gateView(gates)?.kinds) ? gates.kinds : [];
  if (kinds.includes("RISK")) return GATE_ALERT_CLASSES.RISK;
  if (kinds.includes("SYSTEM_OR_DATA")) return GATE_ALERT_CLASSES.SYSTEM_OR_DATA;
  return GATE_ALERT_CLASSES.NEUTRAL;
}

// The gate authority as every surface shows it: the backend's summary, and directly under it the
// backend's framing of that summary. Both sentences are the backend's own, for every state
// (detail/gate_kinds.py); nothing here words a framing, and the two are never shown apart. They
// share one alert class, so the stylesheet draws them as one group.
function hasGateFraming(gates) {
  return Boolean(gates && backendText(gates.summary) && backendText(gates.framing));
}

function gateFramingBlocks(gates) {
  if (!hasGateFraming(gates)) return [];
  const alert = gateAlertClass(gates);
  return [
    textBlock("p", gates.summary, `decision-gates ${alert}`),
    textBlock("p", gates.framing, `decision-gate-framing ${alert}`),
  ];
}

// Each active gate, listed under the authority: the backend's headline and its detail sentence,
// one gate a line (as the older gate brief listed its reasons).
function gateDetailList(gates) {
  const lines = (Array.isArray(gates?.blocks) ? gates.blocks : [])
    .map((block) => [backendText(block?.headline), backendText(block?.detail)])
    .filter(([headline, detail]) => headline && detail)
    .map(([headline, detail]) => `${headline}: ${detail}`);
  if (!lines.length) return [];
  const list = listBlock(lines);
  list.classList.add("decision-gate-list");
  return [list];
}

function decisionDataText(data = {}) {
  const age = Number.isFinite(data.latest_candle_age_seconds)
    ? ` Latest candle ${data.latest_candle_age_seconds}s old.`
    : "";
  return data.summary ? `${data.state}: ${data.summary}${age}` : data.state || "n/a";
}

function notAssessedByView(payload) {
  return decisionViewOf(payload)?.range?.assessed === false;
}

function legacyProbabilityRows(payload, rows) {
  return notAssessedByView(payload)
    ? rows.map(([label]) => [label, NOT_ASSESSED_TEXT])
    : rows;
}

function decisionEvidenceText(evidence = {}) {
  if (evidence.directional_evidence_hold) {
    return "Directional evidence under review (the hold is active)";
  }
  const outcomes =
    evidence.resolved_outcomes === null || evidence.resolved_outcomes === undefined
      ? null
      : `${evidence.resolved_outcomes} resolved ${evidence.resolved_outcomes === 1 ? "outcome" : "outcomes"}`;
  return [evidence.skill_verdict, outcomes, evidence.reliability_status].filter(Boolean).join(" · ")
    || "Unavailable";
}

// `part`: every row, the three "chances", or the "rest": neither these nor the save's.
function decisionViewRows(payload, view, part = "all") {
  const display = payload.frontend_display || {};
  const data = view.data || {};
  const time = view.time || {};
  const range = view.range || {};
  const cost = view.cost || {};
  const notAssessed = range.assessed === false;
  const context = [
    [
      "Asset · venue",
      `${payload.normalized_symbol} · ${VENUE_LABELS[data.venue] || data.venue || "n/a"}`,
    ],
    [
      "Reference close (Vietnam)",
      time.reference_close_utc ? formatVietnamTime(time.reference_close_utc) : "n/a",
    ],
    ["Reference close (UTC)", time.reference_close_utc || "n/a"],
    ["Horizon end (Vietnam)", time.horizon_end_utc ? formatVietnamTime(time.horizon_end_utc) : "n/a"],
    ["Horizon end (UTC)", time.horizon_end_utc || "n/a"],
    ["Data", decisionDataText(data)],
  ];
  const STORAGE_ROW_LABEL = "Storage";
  const storage = [
    STORAGE_ROW_LABEL,
    persistenceStatusText(
      payload.debug?.persistence_status || payload.detail_view?.debug_lite?.persistence_status,
    ),
  ];
  const chances = [
    [
      "In band (inside the decision band)",
      notAssessed
        ? NOT_ASSESSED_TEXT
        : `${formatFractionPct(range.in_band_frac)} (band ±${formatFractionPct(range.decision_band_frac)})`,
    ],
    ["Up (above the band)", notAssessed ? "Not assessed" : formatFractionPct(range.up_frac)],
    ["Down (below the band)", notAssessed ? "Not assessed" : formatFractionPct(range.down_frac)],
  ];
  if (part === "chances") return chances;
  const evidence = [
    [
      "Evidence level",
      view.accepted_claim
        ? view.headline
        : display.model_readiness_label || range.evidence_level || "n/a",
    ],
    ["Round-trip cost", formatFractionPct(cost.round_trip_cost_frac)],
    ...costCaveatRows(cost),
    ["Evidence", decisionEvidenceText(view.evidence)],
    [dispositionLabel(view), display.disposition],
  ];
  if (part === "rest") return [...context, ...evidence];
  return [...context, storage, ...chances, ...evidence];
}

// What the backend says about a cost it could not estimate in full (the view's `cost.caveat`, a
// saved run's too): its own sentence, on a row of its own directly under the cost. The frontend
// words nothing: with no sentence there is no row.
function costCaveatRows(cost) {
  const caveat = cost && typeof cost.caveat === "string" ? cost.caveat.trim() : "";
  return caveat ? [["Cost note", caveat]] : [];
}

// A value a reopened run's rows OUTSIDE its own block read from the view built from its stored
// record (the exact-final review's minor m3): the row's own value when the screen has one; else,
// for a reopened run, what that view holds, or the sentence that the record does not hold it. So
// one row never reads "n/a" for a value another row of the same screen shows. Without such a view
// the row's own value stands.
function keptValue(saved, own, kept) {
  if (own !== null && own !== undefined) return own;
  return saved ? savedValue(kept) : own;
}

// A reopened run's stored market-data block (the release-prep review's minor M-1). The screen's
// Market Data v2 section shows it whole: detail/builder.py copies each of its values from the
// analysis's data quality. A live analysis has none here: its rows read its own response.
function storedMarketBlock(saved, details) {
  const block = details?.market_data_v2_detail;
  return saved && block && typeof block === "object" && !Array.isArray(block) ? block : null;
}

// A row that repeats a value of that block: the row's own value when the screen has one; else,
// for a reopened run, the value the block holds, as its table below shows it (one it holds as
// null reads "n/a" in both places). Without the block the row's own value stands.
function storedMarketValue(market, own, key) {
  if (own !== null && own !== undefined) return own;
  return market ? market[key] : own;
}

// The Provider State rows whose values the market-data block also holds. A reopened run's history
// row carries no provider state, so for a value the block holds the row is left out: the block's
// table below shows it, and the row would only read "n/a" beside it.
function providerCrossRows(providerState, market) {
  const rows = [
    ["Cross-provider state", "cross_provider_state"],
    ["Fallback to single provider", "fallback_to_single_provider"],
    ["Disagreement bps", "disagreement_bps"],
  ];
  return rows.filter(([, key]) => {
    const own = providerState[key];
    const shownBelow = market && Object.prototype.hasOwnProperty.call(market, key);
    return (own !== null && own !== undefined) || !shownBelow;
  }).map(([label, key]) => [label, providerState[key]]);
}

// A reopened run's stored news add-on state (the release-prep review's minor MINOR-1). The
// screen's News Add-on section shows it whole: detail/builder.py stores the analysis's own news
// add-on state, the object a live analysis's news rows read. A live analysis has none here.
function storedNewsState(saved, details) {
  const state = details?.news_detail?.news_addon_state;
  return saved && state && typeof state === "object" && !Array.isArray(state) ? state : null;
}

// A news row that repeats a value of that state: the row's own value when the screen has one;
// else, for a reopened run, the value the state holds, as its table shows it. Without the state
// the row's own value stands.
function storedNewsValue(news, own, key) {
  if (own !== null && own !== undefined) return own;
  return news ? news[key] : own;
}

// A value of a saved run's view: what the stored record holds, or, where the backend gives none,
// the sentence that says it is not kept. Never "n/a": a reopened run says what it does not store.
function savedValue(value, format = (kept) => kept) {
  return value === null || value === undefined ? LIST_NOT_KEPT_TEXT : format(value);
}

// The rows of a reopened run, under the labels a live analysis uses for the same values.
// `part`: every row, the three "chances", or the "rest" without them.
function savedRunRows(payload, saved, part = "all") {
  const time = saved.time || {};
  const range = saved.range || {};
  const evidence = saved.evidence || {};
  const notAssessed = range.assessed === false;
  const asset = payload.normalized_symbol || payload.symbol;
  const venue = savedValue(saved.venue, (kept) => VENUE_LABELS[kept] || kept);
  const band = range.decision_band_frac;
  const banded = band === null || band === undefined ? "" : ` (band ±${formatFractionPct(band)})`;
  const context = [
    // A value the record does not hold is said on a row of its own, never inside another value.
    ...(saved.venue
      ? [["Asset · venue", `${asset} · ${venue}`]]
      : [["Asset", asset], ["Venue", venue]]),
    ["Reference close (Vietnam)", savedValue(time.reference_close_utc || null, formatVietnamTime)],
    ["Reference close (UTC)", savedValue(time.reference_close_utc)],
    ["Horizon end (Vietnam)", savedValue(time.horizon_end_utc || null, formatVietnamTime)],
    ["Horizon end (UTC)", savedValue(time.horizon_end_utc)],
  ];
  const chances = [
    [
      "In band (inside the decision band)",
      notAssessed
        ? NOT_ASSESSED_TEXT
        : savedValue(range.in_band_frac, (kept) => `${formatFractionPct(kept)}${banded}`),
    ],
    [
      "Up (above the band)",
      notAssessed ? "Not assessed" : savedValue(range.up_frac, formatFractionPct),
    ],
    [
      "Down (below the band)",
      notAssessed ? "Not assessed" : savedValue(range.down_frac, formatFractionPct),
    ],
  ];
  if (part === "chances") return chances;
  return [
    ...context,
    ...(part === "rest" ? [] : chances),
    ["Evidence level", savedValue(evidence.level ?? evidence.probability_type)],
    ["Round-trip cost", savedValue(saved.cost?.round_trip_cost_frac, formatFractionPct)],
    ...costCaveatRows(saved.cost),
    [
      "Evidence",
      evidence.directional_evidence_hold
        ? decisionEvidenceText(evidence)
        : savedValue(evidence.skill_verdict),
    ],
    ...(saved.reference
      ? []
      : [
          ["Calibration", savedValue(evidence.calibration_status)],
          ["Reliability", savedValue(evidence.reliability_status)],
        ]),
    // Without a readable gate result there is no disposition to show: the block says so above.
    ...(gateView(saved.gates) ? [[dispositionLabel(null), savedValue(saved.disposition)]] : []),
  ];
}

// What a stored run holds beside its result, for the technical part of its detail. `above` says
// what the detail already shows: the chances, and the sentences that explain them. The gates'
// summary names in one sentence what the reasons above say one by one. Every sentence is the
// backend's.
function renderSavedRun(payload, saved, above = {}) {
  const gates = gateView(saved.gates);
  const range = saved.range || {};
  const sentence = (text, className) =>
    backendText(text) ? [textBlock("p", text, className)] : [];
  return section("Saved analysis", [
    ...(gates && storedReasons(gates).length
      ? sentence(gates.summary, `decision-gates ${gateAlertClass(gates)}`)
      : []),
    keyValueTable(savedRunRows(payload, saved, above.chances ? "rest" : "all")),
    ...(above.meaning
      ? []
      : [...sentence(range.explanation, "muted"), ...sentence(range.meaning, "muted")]),
    ...sentence(saved.cost?.label, "muted"),
  ]);
}

// The save receipt (owner ruling D4; plan §14.2 item 4). Whether an analysis was saved is known
// only after its response. So the backend is asked for that analysis's receipt (the overview's one
// walk over its saves), and the state it gives is shown on the board and in the detail. Nothing is
// worked out here. PROVISIONAL wording, pending the owner's approval.
const SAVE_RECEIPT_SCHEMA_VERSION = "save_receipt.v1";
const SAVE_RECEIPT_TEXT = {
  SAVED: "Saved to Recent Analysis history",
  PENDING: "Saving… not yet confirmed",
  // FAILED is every save the backend holds no acknowledgement of, among them one that may have
  // committed unconfirmed and a partial one. So the sentence says "not confirmed", never "not
  // saved".
  FAILED:
    "Save not confirmed: this analysis may be missing from Recent Analysis history after a " +
    "restart",
  NOT_RETAINED: "Not retained: no storage is configured",
};
// The state of a receipt the backend gave for this run, or null when the answer is not one this
// page can read: no answer, another schema version, another run's receipt, an unknown state.
function saveReceiptState(receipt, runId) {
  const readable =
    receipt &&
    receipt.schema_version === SAVE_RECEIPT_SCHEMA_VERSION &&
    receipt.run_id === runId &&
    typeof receipt.state === "string" &&
    Object.prototype.hasOwnProperty.call(SAVE_RECEIPT_TEXT, receipt.state);
  return readable ? receipt.state : null;
}

// What a served reference's SAVED means, in the backend's own sentence; null for any other
// analysis.
function referenceHistoryLine(payload = {}) {
  const reference = payload.reference_state;
  return reference?.status === "SERVED" ? backendText(reference.display?.history_line) : null;
}

// A save's state in words. Without an answer that can be read a save is not confirmed.
function saveStateText(state, payload = {}) {
  if (state === "SAVED" || state === "SESSION") {
    return referenceHistoryLine(payload) ?? SAVE_RECEIPT_TEXT.SAVED;
  }
  return SAVE_RECEIPT_TEXT[state] ?? SAVE_RECEIPT_TEXT.FAILED;
}

// The only place that asks for a receipt.
function requestSaveReceipt(payload) {
  return sessionApi(`/v1/analyze/receipt/${encodeURIComponent(payload.run_id)}`);
}

function appendDefinitionRows(dl, values) {
  for (const [label, value] of values) {
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = label;
    // A list of objects (a news provider's status, for one) is shown whole, as the detail tables
    // show one: its JSON, every field the backend gives. As text it would read "[object Object]".
    if (Array.isArray(value) && value.some((item) => item && typeof item === "object")) {
      dd.append(nestedValueBlock(value));
    } else {
      dd.textContent = formatValue(value);
    }
    dl.append(dt, dd);
  }
}

// A sign-out on its way: settled once it is answered, and the page is what the answer makes of it.
let signingOut = null;

// One coin in one timeframe: the only place that asks for a single analysis. From the press on the
// sign-out nothing is sent until that is answered: then the session is over, or, if it could not be
// ended, a run goes on where it stood.
async function requestAnalysis(symbol, analysisMode, timeframe) {
  if (signingOut) {
    const generation = sessionGeneration;
    await signingOut;
    if (workspace.hidden || generation !== sessionGeneration) throw new Error("Analysis failed.");
  }
  return sessionApi("/v1/analyze", {
    method: "POST",
    body: JSON.stringify({ symbol, analysis_mode: analysisMode, timeframe }),
  });
}

function uniqueRecentValues(runs, key, preferredOrder = null) {
  const values = [...new Set(runs.map((run) => run[key]).filter((value) => value != null))];
  if (preferredOrder == null) {
    return values.sort();
  }
  return values.sort((left, right) => {
    const leftIndex = preferredOrder.indexOf(left);
    const rightIndex = preferredOrder.indexOf(right);
    if (leftIndex === -1 && rightIndex === -1) {
      return left < right ? -1 : left > right ? 1 : 0;
    }
    if (leftIndex === -1) return 1;
    if (rightIndex === -1) return -1;
    return leftIndex - rightIndex;
  });
}

function filterRecentRuns(runs, filters) {
  return runs.filter(
    (run) =>
      (!filters.symbol || run.symbol === filters.symbol) &&
      (!filters.timeframe || run.primary_timeframe === filters.timeframe) &&
      (!filters.mode || run.analysis_mode === filters.mode),
  );
}

function recentSourceLabel(run) {
  const parts = [];
  const dataSource = String(run.data_source || "").trim();
  if (dataSource) {
    parts.push(dataSource);
  }
  if (run.is_live_data === false) parts.push("Not live data");
  return parts.join(" · ");
}

function recentEmptyMessage(totalCount, sourceNote) {
  return totalCount === 0
    ? `No recent analyses yet.${sourceNote}`
    : `No recent analyses match the selected filters.${sourceNote}`;
}

// `names`: the values are coin names, which are never translated.
function setRecentFilterOptions(select, values, allLabel, { names = false, words = {} } = {}) {
  const selected = select.value;
  select.replaceChildren();
  const all = document.createElement("option");
  all.value = "";
  all.textContent = allLabel;
  select.append(all);
  for (const value of values) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = words[value] ?? value;
    if (names) option.setAttribute("data-keep-text", "");
    select.append(option);
  }
  select.value = values.includes(selected) ? selected : "";
}

function populateRecentFilters(runs) {
  setRecentFilterOptions(
    document.querySelector("#recentSymbolFilter"),
    uniqueRecentValues(runs, "symbol"),
    "All symbols",
    { names: true },
  );
  setRecentFilterOptions(
    document.querySelector("#recentTimeframeFilter"),
    uniqueRecentValues(runs, "primary_timeframe", singleTimeframes),
    "All timeframes",
    { words: FRAME_NAMES },
  );
  setRecentFilterOptions(
    document.querySelector("#recentModeFilter"),
    uniqueRecentValues(runs, "analysis_mode"),
    "All modes",
  );
}

function selectedRecentFilters() {
  return {
    symbol: document.querySelector("#recentSymbolFilter").value,
    timeframe: document.querySelector("#recentTimeframeFilter").value,
    mode: document.querySelector("#recentModeFilter").value,
  };
}

// The history row whose record is open, or null: its button and the record.
let openRecord = null;

function closeRecord() {
  if (!openRecord) return;
  openRecord.record?.remove();
  openRecord.button.setAttribute("aria-expanded", "false");
  openRecord = null;
}

// The coin's own name in a market's: AVAX for AVAX/USDT.
function coinOf(symbol) {
  return coinsFromNames(symbol)[0] ?? String(symbol);
}

// One coin, one timeframe: "HOME · 4 giờ".
function runTitle(run) {
  const symbol = run.normalized_symbol || run.symbol;
  const timeframe = FRAME_NAMES[run.primary_timeframe] ?? run.primary_timeframe;
  return [symbol ? coinOf(symbol) : null, timeframe].filter(Boolean).join(" · ");
}

function recentRow(run) {
  const title = runTitle(run);
  const time = textBlock("time", vietnamMoment(run.as_of_utc) ?? "Time unavailable");
  time.dateTime = run.as_of_utc || "";
  const source = recentSourceLabel(run);
  const facts = [
    time,
    ...(source ? [textBlock("span", source)] : []),
    textBlock("span", run.analysis_mode || "Mode unavailable"),
  ];
  const when = make("p", "when", ...facts.flatMap((fact, at) => (at ? [" · ", fact] : [fact])));
  const name = title ? coinName(title) : textBlock("h3", "Symbol unavailable", "name");
  const row = make("li", "", name);
  if (run.detail_available) {
    const open = pressable("quiet", "Xem lại", () => openRun(run, row, open));
    open.setAttribute("aria-label", `Xem lại ${title}`);
    open.setAttribute("aria-expanded", "false");
    row.append(open, when);
  } else {
    row.append(when, textBlock("p", "Full breakdown not available after restart.", "when"));
  }
  return row;
}

function renderRecentRuns(runs, source) {
  const status = document.querySelector("#recentStatus");
  closeRecord();
  document.querySelector("#recentList").replaceChildren(...runs.map(recentRow));
  const sourceNote = source === "in_process" ? " History is not durable right now." : "";
  status.textContent = runs.length
    ? `${runs.length} recent ${runs.length === 1 ? "analysis" : "analyses"}.${sourceNote}`
    : recentEmptyMessage(recentRuns.length, sourceNote);
}

// Opens the stored record of one run under its row. It reads that record and analyses nothing.
async function openRun(run, row, button) {
  const again = openRecord?.button === button;
  closeRecord();
  if (again) return;
  const mine = { button, record: null };
  openRecord = mine;
  button.setAttribute("aria-expanded", "true");
  let stored = null;
  try {
    stored = await sessionApi(`/v1/analyze/detail/${encodeURIComponent(run.run_id)}`);
  } catch {
    // The record says so in its own place.
  }
  if (openRecord !== mine) return;
  mine.record = storedDetail(run, stored, () => {
    closeRecord();
    button.focus();
  });
  row.append(mine.record);
}

// A stored run in the form of a live detail: what a record lacks, its result with every reason
// once, and the rest in closed parts. The backend builds the view when the record is read.
function storedDetail(run, stored, close) {
  const saved = savedRunViewOf(stored);
  if (!saved) {
    const parts = [textBlock("p", "Detail Analysis is unavailable for this result.")];
    return detailFrame(runTitle(run), null, close, parts, []);
  }
  const without =
    "Bản đã lưu không kèm vạch đỏ, ba khả năng (lên, đứng yên, xuống) và mức có thể mất trong " +
    "24 giờ. Phân tích lại sẽ cho kết quả mới, không khôi phục số cũ.";
  const when = vietnamMoment(run.as_of_utc);
  const reference = storedReferencePart(run, saved);
  const old = reference ? null : storedFormulaFold(run, stored, saved);
  const above = { chances: hasChances(saved) && Boolean(reference || old), meaning: Boolean(old) };
  return detailFrame(
    runTitle(run),
    `Khung ${run.primary_timeframe}${when ? `, phân tích lúc ${when} (giờ Việt Nam)` : ""}`,
    close,
    [
      make("section", "", textBlock("p", without)),
      storedResultPart(saved),
      ...(reference ? [reference] : []),
    ],
    [
      ...(old ? [old] : []),
      detailFold("Thông tin khác (kỹ thuật)", () => [
        renderSavedRun(run, saved, above),
        ...technicalSections(run, stored),
      ]),
    ],
  );
}

// The head of the result as a live analysis has it, none where the gates said another thing; then
// each gate that was active, in the backend's order and in its fuller sentence, and how to read
// them.
function storedResultPart(saved) {
  const headline = backendText(saved.no_trade_headline);
  const head = headline ? textBlock("strong", headline, "stamp") : null;
  const gates = gateView(saved.gates);
  if (!gates) {
    // The backend's note stands in the reasons' place, in the neutral style: never the risk or the
    // amber one (the release-prep review's minor M-4).
    const note = backendText(saved.gates_note);
    const look = `decision-gate-note ${GATE_ALERT_CLASSES.NEUTRAL}`;
    return detailPart("Kết quả kiểm tra", head, note ? textBlock("p", note, look) : null);
  }
  const reasons = storedReasons(gates);
  return detailPart(
    "Kết quả kiểm tra",
    head,
    reasons.length ? make("ul", "why-list", ...reasons) : textBlock("p", gates.summary),
    textBlock("p", gates.framing, "aside"),
  );
}

function storedReasons(gates) {
  return (Array.isArray(gates.blocks) ? gates.blocks : [])
    .map((block) => [backendText(block?.detail) ?? backendText(block?.headline), block])
    .filter(([text]) => text)
    .map(([text, block]) => reasonItem(text, block));
}

function hasChances(saved) {
  const { in_band_frac: inBand, up_frac: up, down_frac: down } = saved.range ?? {};
  return [inBand, up, down].some((share) => Number.isFinite(share));
}

// Every figure of the older formula that a record holds, in one closed part under the name of the
// method that the record names. Null for a record that holds none, or whose figures the backend
// does not call the formula's.
function storedFormulaFold(run, stored, saved) {
  const { explanation, meaning } = saved.range ?? {};
  if (!hasChances(saved) || !backendText(explanation)) return null;
  const { score_detail: score, probability_detail: probability } = stored;
  return detailFold(BOARD_WORDS.oldFormula, () => [
    textBlock("p", savedValue(saved.evidence?.probability_type ?? saved.evidence?.level)),
    textBlock("p", explanation),
    keyValueTable([
      ...savedRunRows(run, saved, "chances"),
      ["Directional edge", savedValue(score?.directional_edge, formatFractionPct)],
      [
        "Directional balance",
        savedValue(probability?.horizons?.H_primary?.p_up_user_norm_frac, formatFractionPct),
      ],
      ["Score", savedValue(score?.total_score)],
    ]),
    backendText(meaning) ? textBlock("p", meaning, "aside") : null,
  ]);
}

// A descriptive reference stays in sight, as in a live detail.
function storedReferencePart(run, saved) {
  const display = renderReferenceDisplay(saved.reference);
  if (!display) return null;
  const label = backendText(saved.evidence?.level);
  return make(
    "section",
    "reference",
    display,
    hasChances(saved) ? keyValueTable(savedRunRows(run, saved, "chances")) : null,
    label ? textBlock("p", label, "aside") : null,
  );
}

async function loadRecentRuns() {
  const target = document.querySelector("#recentList");
  const status = document.querySelector("#recentStatus");
  target.replaceChildren();
  status.textContent = "Loading recent analyses…";
  try {
    const payload = await sessionApi("/v1/runs");
    recentRuns = Array.isArray(payload.runs) ? payload.runs : [];
    recentRunsSource = payload.source;
    populateRecentFilters(recentRuns);
    renderRecentRuns(filterRecentRuns(recentRuns, selectedRecentFilters()), recentRunsSource);
    return true;
  } catch (error) {
    target.replaceChildren();
    status.textContent = `Recent analyses could not be loaded: ${error.message || "Request failed"}`;
    return false;
  }
}

for (const selector of ["#recentSymbolFilter", "#recentTimeframeFilter", "#recentModeFilter"]) {
  document.querySelector(selector).addEventListener("change", () => {
    renderRecentRuns(filterRecentRuns(recentRuns, selectedRecentFilters()), recentRunsSource);
  });
}

document.querySelector("#clearRecentFilters").addEventListener("click", () => {
  for (const selector of ["#recentSymbolFilter", "#recentTimeframeFilter", "#recentModeFilter"]) {
    document.querySelector(selector).value = "";
  }
  renderRecentRuns(recentRuns, recentRunsSource);
});

function section(title, children) {
  const node = document.createElement("section");
  node.className = "detail-section";
  const heading = document.createElement("h3");
  heading.textContent = title;
  node.append(heading, ...children);
  return node;
}

function keyValueTable(values) {
  const dl = document.createElement("dl");
  dl.className = "detail-kv";
  appendDefinitionRows(dl, values);
  return dl;
}

// An object or a list the backend gives, shown whole: a fold that names its size, over its JSON.
// A list's size reads "0 items", "1 item", "2 items"; an object's fold reads "View".
function nestedValueBlock(item) {
  const nested = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = Array.isArray(item)
    ? `${item.length} ${item.length === 1 ? "item" : "items"}`
    : "View";
  const pre = document.createElement("pre");
  pre.textContent = JSON.stringify(item, null, 2);
  nested.append(summary, pre);
  return nested;
}

function objectTable(value) {
  const table = document.createElement("table");
  table.className = "detail-table";
  const body = document.createElement("tbody");
  for (const [key, item] of Object.entries(value || {})) {
    const row = document.createElement("tr");
    const label = document.createElement("th");
    const content = document.createElement("td");
    label.textContent = key.replaceAll("_", " ");
    if (item && typeof item === "object") {
      content.append(nestedValueBlock(item));
    } else {
      content.textContent = formatValue(item);
    }
    row.append(label, content);
    body.append(row);
  }
  table.append(body);
  return table;
}

function listBlock(items = []) {
  const list = document.createElement("ul");
  list.className = "detail-list";
  for (const item of items || []) {
    const entry = document.createElement("li");
    entry.textContent = String(item);
    list.append(entry);
  }
  if (!list.children.length) {
    const entry = document.createElement("li");
    entry.textContent = "none";
    list.append(entry);
  }
  return list;
}

function jsonFilename(payload) {
  const symbol = String(payload.normalized_symbol || payload.symbol || "symbol")
    .replaceAll("/", "-")
    .replace(/[^\w.-]+/g, "-");
  const timeframe = payload.timeframes?.primary ? `${payload.timeframes.primary}_` : "";
  const runId = payload.run_id || "run";
  return `ucpe_${symbol}_${timeframe}${runId}.json`;
}

function downloadPayloadJson(payload) {
  const blob = new Blob([JSON.stringify(payload, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = jsonFilename(payload);
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function downloadJsonButton(payload) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "download-json-button quiet";
  button.textContent = "Download JSON";
  button.addEventListener("click", () => downloadPayloadJson(payload));
  return button;
}

// What a reopened run shows for a value its stored record does not hold (savedValue).
const LIST_NOT_KEPT_TEXT = "Not kept in saved history.";

function backendText(value) {
  return typeof value === "string" && value.trim() ? value.trim() : null;
}

function textBlock(tagName, text, className = "") {
  const node = document.createElement(tagName);
  node.textContent = text;
  if (className) {
    node.className = className;
  }
  return node;
}

function make(tagName, className = "", ...content) {
  const node = document.createElement(tagName);
  if (className) node.className = className;
  node.append(...content.filter((part) => part !== null && part !== undefined && part !== ""));
  return node;
}

function pressable(className, text, act) {
  const button = textBlock("button", text, className);
  button.type = "button";
  button.addEventListener("click", act);
  return button;
}

function decisionBadge(text, tone = "neutral", alert = "") {
  const classes = `decision-badge decision-badge-${tone}${alert ? ` ${alert}` : ""}`;
  return textBlock("span", text, classes);
}

function orderedActionability(items) {
  if (!Array.isArray(items)) {
    return [];
  }
  return [...items]
    .filter((item) => item && typeof item === "object")
    .sort((left, right) => {
      const leftPriority = Number.isFinite(left.priority) ? left.priority : 999;
      const rightPriority = Number.isFinite(right.priority) ? right.priority : 999;
      return leftPriority - rightPriority;
    });
}

// The checks the screen lists. The backend's last check restates the label of the older
// decision card ("Final decision"), which is retired from the default screen: it is not listed,
// and it never puts up the card's BLOCK banner by itself. The one on the directional edge repeats
// a figure that stands with the others of its method (renderProbabilityInterpretation).
const RETIRED_CHECKS = ["final_decision", "directional_edge"];

function shownChecks(items) {
  return orderedActionability(items).filter((item) => !RETIRED_CHECKS.includes(item.key));
}

function decisionStatusTone(status) {
  return {
    BLOCK: "block",
    WARN: "warn",
    PASS: "pass",
    INFO: "info",
    UNKNOWN: "unknown",
  }[status] || "unknown";
}

function renderActionabilityRow(item = {}, payload = {}) {
  const status = backendText(item.status) || "UNKNOWN";
  const row = document.createElement("article");
  // A check that blocks restates the gate result: it takes the gate view's alert class. Every
  // other status keeps its own style.
  const alert = status === "BLOCK" ? gateAlertClass(gateViewOf(payload)) : "";
  row.className = `actionability-row actionability-${decisionStatusTone(status)}${
    alert ? ` ${alert}` : ""
  }`;
  const header = document.createElement("div");
  header.className = "actionability-row-header";
  header.append(decisionBadge(status, decisionStatusTone(status), alert));
  header.append(textBlock("strong", backendText(item.label) || backendText(item.key) || "Check"));
  if (Number.isFinite(item.priority)) {
    header.append(textBlock("span", `#${item.priority}`, "actionability-priority"));
  }
  row.append(header);
  if (backendText(item.plain_english)) {
    row.append(textBlock("p", item.plain_english));
  }
  const view = decisionViewOf(payload);
  if (item.key === "data_quality" && view && view.data?.state !== "OK") {
    // The view's data state qualifies this check: the data passed it, and the view says why it is
    // still not plain live data.
    row.append(textBlock("p", `Decision view: ${decisionDataText(view.data)}`, "decision-warning"));
  }
  const evidence = Array.isArray(item.evidence_refs) ? item.evidence_refs.filter(Boolean) : [];
  if (evidence.length) {
    row.append(textBlock("p", `Evidence: ${evidence.join(", ")}`, "actionability-evidence"));
  }
  return row;
}

function renderActionabilityStack(items, payload = {}) {
  const wrapper = document.createElement("div");
  wrapper.className = "decision-subsection";
  wrapper.append(textBlock("h4", "Actionability stack"));
  const stack = document.createElement("div");
  stack.className = "actionability-stack";
  const ordered = shownChecks(items);
  for (const item of ordered) {
    stack.append(renderActionabilityRow(item, payload));
  }
  if (!ordered.length) {
    stack.append(textBlock("p", "Actionability detail unavailable.", "muted"));
  }
  wrapper.append(stack);
  return wrapper;
}

function probabilityValues(probability = {}) {
  return [
    ["Up", formatFractionPct(probability.p_up)],
    ["Down", formatFractionPct(probability.p_down)],
    ["In band", formatFractionPct(probability.p_timeout)],
    ["Directional edge", formatFractionPct(probability.directional_edge)],
    ["Up + Down (outside the band)", formatFractionPct(probability.resolution_probability)],
    ["Directional balance", formatFractionPct(probability.directional_balance)],
  ];
}

// The stored method whose figures stand under BOARD_WORDS.oldFormula. A served reference is another
// one: it keeps its own title and sentences.
const OLD_FORMULA = "UNCALIBRATED_HEURISTIC_6BAR_OUTCOME";

// Every figure of the method that the gates, the stored record and the scoring use, in one place:
// the page's own three shares come from another one (chancesPart).
function renderProbabilityInterpretation(probability = {}, timeframeRole = {}, payload = {}) {
  // Under an accepted claim the view's detail states what the percentages carry, in place of
  // the heuristic reading, its "informational only" badge and its reliability warning.
  const accepted = acceptedViewOf(payload);
  const view = decisionViewOf(payload);
  const { probability_type: method } = payload.decision_brief ?? {};
  const old = !accepted && method === OLD_FORMULA;
  const card = document.createElement("article");
  card.className = "decision-context-card probability-interpretation";
  if (probability.informational_only === true && !accepted) {
    card.classList.add("probability-informational");
  }
  const heading = document.createElement("div");
  heading.className = "decision-context-heading";
  heading.append(textBlock("h4", old ? BOARD_WORDS.oldFormula : "Probability interpretation"));
  if (probability.informational_only === true && !accepted) {
    heading.append(decisionBadge("Informational only", "warn"));
  }
  card.append(heading);
  if (old) card.append(textBlock("p", method));
  card.append(...referenceWords(payload));
  // Where the view assesses nothing, no directional reading is shown beside it.
  const assessed = !notAssessedByView(payload);
  if (assessed && backendText(probability.interpretation_label)) {
    card.append(decisionBadge(probability.interpretation_label, "info"));
  }
  if (accepted) {
    card.append(textBlock("p", accepted.detail, "decision-context-copy"));
  } else if (assessed && backendText(probability.plain_english)) {
    card.append(textBlock("p", probability.plain_english, "decision-context-copy"));
  }

  // The view has the first three of these values, with the width of the band.
  const values = legacyProbabilityRows(payload, probabilityValues(probability));
  const rawValues = keyValueTable([
    ...(view ? [...decisionViewRows(payload, view, "chances"), ...values.slice(3)] : values),
    ["Score", payload.frontend_display?.total_score],
  ]);
  if (timeframeRole.raw_probability_hidden_by_default === true) {
    const advanced = document.createElement("details");
    advanced.className = "decision-advanced-probability";
    advanced.append(
      textBlock("summary", accepted ? "Advanced probability" : "Advanced heuristic probability"),
    );
    advanced.append(rawValues);
    card.append(advanced);
  } else {
    card.append(rawValues);
  }
  for (const text of [view?.range?.meaning, view?.range?.explanation]) {
    if (backendText(text)) card.append(textBlock("p", text, "muted"));
  }
  const measured = old && payload.first_screen ? firstScreenOf(payload)?.old_chances : null;
  if (measured) {
    const { headline, lines, source_line: source, disclaimer } = measured;
    card.append(
      textBlock("b", headline),
      ...[...lines, source, disclaimer].map((line) => textBlock("p", line)),
    );
  }

  if (!accepted && backendText(probability.reliability_warning)) {
    card.append(textBlock("p", probability.reliability_warning, "decision-warning"));
  }
  if (backendText(timeframeRole.plain_english)) {
    card.append(textBlock("p", timeframeRole.plain_english, "muted"));
  }
  card.append(
    keyValueTable([
      ["Timeframe role", timeframeRole.role],
      ["Tactical", timeframeRole.tactical],
      ["Raw probability secondary", timeframeRole.raw_probability_hidden_by_default],
    ]),
  );
  return card;
}

function hasPayloadValue(value) {
  return value !== null && value !== undefined;
}

async function loadCalibrationDiagnostics() {
  const now = Date.now();
  if (
    calibrationDiagnosticsCache &&
    now - calibrationDiagnosticsCachedAt < calibrationDiagnosticsCacheTtlMs
  ) {
    return calibrationDiagnosticsCache;
  }
  if (calibrationDiagnosticsRequest) {
    return calibrationDiagnosticsRequest;
  }

  calibrationDiagnosticsRequest = sessionApi("/v1/calibration")
    .catch(() => ({
      status: "UNAVAILABLE",
      timeframes: [],
      warnings: ["Calibration diagnostics unavailable. Keep using heuristic status."],
    }))
    .then((payload) => {
      calibrationDiagnosticsCache = payload;
      calibrationDiagnosticsCachedAt = Date.now();
      return payload;
    })
    .finally(() => {
      calibrationDiagnosticsRequest = null;
    });
  return calibrationDiagnosticsRequest;
}

function formatCalibrationMetric(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "—";
  }
  return value.toFixed(4).replace(/0+$/, "").replace(/\.$/, "");
}

function formatCalibrationPercent(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "—";
  }
  return formatPct(value * 100, 1);
}

function formatCalibrationCount(value) {
  return Number.isInteger(value) && value >= 0 ? String(value) : "—";
}

function calibrationGateLabel(gate) {
  return (
    {
      NO_SAMPLES: "No samples",
      INSUFFICIENT_SAMPLE: "Insufficient sample",
      WARMING_UP: "Warming up",
      PRELIMINARY_MEASURED: "Preliminary measured",
      MEASURED: "Measured",
    }[gate] || "Unavailable"
  );
}

function calibrationGateClass(gate) {
  return (
    {
      NO_SAMPLES: "none",
      INSUFFICIENT_SAMPLE: "insufficient",
      WARMING_UP: "warming",
      PRELIMINARY_MEASURED: "preliminary",
      MEASURED: "measured",
    }[gate] || "unknown"
  );
}

function calibrationGateNote(gate) {
  return (
    {
      NO_SAMPLES: "No resolved samples yet.",
      INSUFFICIENT_SAMPLE: "Early diagnostic — too few resolved samples to establish reliability.",
      WARMING_UP: "Early diagnostic — reliability not established.",
      PRELIMINARY_MEASURED: "Preliminary diagnostic — reliability remains limited.",
      MEASURED: "Measured calibration diagnostic — not a guarantee.",
    }[gate] || "Calibration status unavailable."
  );
}

function formatOutcomeDistribution(distribution) {
  if (!distribution || typeof distribution !== "object") {
    return "—";
  }
  return `UP ${formatCalibrationCount(distribution.UP)} / DOWN ${formatCalibrationCount(
    distribution.DOWN,
  )} / IN BAND ${formatCalibrationCount(distribution.TIMEOUT)}`;
}

function renderCalibrationVersions(item = {}) {
  const versions = item.versions_present || {};
  const modelVersions = Array.isArray(versions.model_versions)
    ? versions.model_versions.filter((value) => backendText(value))
    : [];
  const methodologyVersions = Array.isArray(versions.methodology_versions)
    ? versions.methodology_versions.filter((value) => backendText(value))
    : [];
  if (!modelVersions.length && !methodologyVersions.length) {
    return null;
  }
  const advanced = document.createElement("details");
  advanced.className = "calibration-version-context";
  advanced.append(textBlock("summary", "Version context"));
  advanced.append(
    keyValueTable([
      ["Model versions", modelVersions.join(", ") || "—"],
      ["Methodology versions", methodologyVersions.join(", ") || "—"],
    ]),
  );
  return advanced;
}

function renderCalibrationTimeframe(item = {}) {
  const gate = backendText(item.sample_gate) || "UNKNOWN";
  const card = document.createElement("article");
  card.className = `calibration-timeframe-card calibration-gate-${calibrationGateClass(gate)}`;
  card.dataset.calibrationTimeframe = backendText(item.timeframe) || "unknown";

  const header = document.createElement("header");
  header.className = "calibration-card-header";
  header.append(textBlock("h5", backendText(item.timeframe) || "Timeframe unavailable"));
  header.append(
    textBlock(
      "span",
      calibrationGateLabel(gate),
      `calibration-gate-badge calibration-gate-badge-${calibrationGateClass(gate)}`,
    ),
  );
  card.append(header);
  card.append(textBlock("p", calibrationGateNote(gate), "calibration-gate-note"));

  const values = [
    ["Resolved sample count", formatCalibrationCount(item.sample_count)],
    ["Sample gate", calibrationGateLabel(item.reliability_status)],
    ["Brier score", formatCalibrationMetric(item.brier_score)],
    ["Log loss", formatCalibrationMetric(item.log_loss)],
    ["Top-label hit rate (diagnostic)", formatCalibrationPercent(item.top_label_hit_rate)],
    ["Outcomes", formatOutcomeDistribution(item.outcome_distribution)],
    [
      "Version mix warning",
      typeof item.version_mix_warning === "boolean"
        ? item.version_mix_warning
          ? "Yes"
          : "No"
        : "—",
    ],
  ];
  if (
    hasPayloadValue(item.valid_count) &&
    item.valid_count !== item.sample_count
  ) {
    values.splice(1, 0, ["Valid resolved samples", formatCalibrationCount(item.valid_count)]);
  }
  card.append(keyValueTable(values));

  const versions = renderCalibrationVersions(item);
  if (versions) {
    card.append(versions);
  }
  if (backendText(item.warning)) {
    card.append(textBlock("p", item.warning, "calibration-item-warning"));
  }
  return card;
}

function renderCalibrationUnavailable(accepted = null) {
  const fallback = document.createElement("div");
  fallback.className = "calibration-unavailable";
  fallback.append(
    textBlock(
      "p",
      accepted
        ? "Calibration diagnostics unavailable."
        : "Calibration diagnostics unavailable. Keep using heuristic status.",
      "muted",
    ),
  );
  return fallback;
}

function renderCalibrationDiagnostics(payload, accepted = null) {
  if (
    payload?.status !== "OK" ||
    !Array.isArray(payload.timeframes) ||
    payload.timeframes.length === 0
  ) {
    return renderCalibrationUnavailable(accepted);
  }

  const wrapper = document.createElement("section");
  wrapper.className = "calibration-diagnostics";
  wrapper.append(textBlock("h4", "Per-timeframe calibration diagnostics"));
  wrapper.append(
    textBlock(
      "p",
      accepted
        ? "Diagnostic only — not profitability evidence, not trade EV."
        : "Early diagnostic only — not accuracy, not profitability evidence, not trade EV.",
      "calibration-disclaimer",
    ),
  );
  const grid = document.createElement("div");
  grid.className = "calibration-grid";
  for (const item of payload.timeframes) {
    grid.append(renderCalibrationTimeframe(item || {}));
  }
  wrapper.append(grid);
  return wrapper;
}

function calibrationDiagnosticsMount() {
  const mount = document.createElement("section");
  mount.className = "calibration-diagnostics-mount";
  mount.setAttribute("data-calibration-diagnostics", "");
  mount.setAttribute("aria-live", "polite");
  mount.append(textBlock("h4", "Live calibration diagnostics"));
  mount.append(textBlock("p", "Read-only diagnostic", "calibration-read-only-label"));
  const content = document.createElement("div");
  content.className = "calibration-diagnostics-content";
  content.append(textBlock("p", "Loading calibration diagnostics…", "muted"));
  mount.append(content);
  return mount;
}

function renderModelQualityEducation() {
  const education = document.createElement("details");
  education.className = "model-quality-education";
  education.append(textBlock("summary", "How to read model quality"));
  education.append(
    keyValueTable([
      ["Heuristic probability", "An early estimate produced before measured calibration is established."],
      ["Insufficient sample", "Too few resolved outcomes are available for a stable quality assessment."],
      ["Measured calibration", "A comparison between forecast probabilities and resolved outcomes after the sample gate is met."],
      ["Brier score", "Average squared probability error; interpret only with a comparable resolved sample."],
      ["Log loss", "A probability error measure that weighs confidently wrong forecasts more heavily."],
      ["Top-label hit rate", "How often the highest-probability label matched the resolved outcome; it is not a complete quality measure."],
      ["Why correctness alone is incomplete", "Probability quality also depends on calibration, sample size, outcome mix, and evaluation context."],
      ["Why this is not profitability evidence", "Forecast diagnostics do not include execution costs, sizing, or realized returns."],
    ]),
  );
  return education;
}

function renderModelQuality(quality = {}, probability = {}, accepted = null) {
  const card = document.createElement("article");
  card.className = "decision-context-card decision-model-quality";
  card.append(textBlock("h4", "Current status"));
  const explanation = accepted
    ? accepted.detail
    : backendText(quality.plain_english) || backendText(quality.warning);
  card.append(
    textBlock(
      "p",
      explanation || "Model quality: not measured yet.",
      "decision-context-copy",
    ),
  );
  const missing = accepted ? NOT_REPORTED_TEXT : "Not measured yet";
  const values = [
    ["Calibration status", quality.calibration_status || missing],
    ["Reliability status", quality.reliability_status || missing],
  ];
  if (hasPayloadValue(quality.reliability_available)) {
    values.push(["Reliability available", quality.reliability_available]);
  }
  if (hasPayloadValue(quality.sample_count)) {
    values.push(["Resolved sample count", quality.sample_count]);
  }
  if (hasPayloadValue(quality.sample_gate)) {
    values.push(["Sample gate", quality.sample_gate]);
  }
  if (hasPayloadValue(quality.brier_score)) {
    values.push(["Brier score", quality.brier_score]);
  }
  if (hasPayloadValue(quality.log_loss)) {
    values.push(["Log loss", quality.log_loss]);
  }
  if (hasPayloadValue(quality.top_label_hit_rate)) {
    values.push(["Top-label hit rate", quality.top_label_hit_rate]);
  }
  card.append(keyValueTable(values));
  if (quality.not_win_rate === true) {
    card.append(textBlock("p", "Historical outcome-rate metric: Not established.", "muted"));
  }
  if (accepted) {
    // The view's detail above states the evidence; no heuristic warning is repeated.
  } else if (backendText(probability.reliability_warning)) {
    card.append(
      textBlock("p", probability.reliability_warning, "model-quality-probability-warning"),
    );
  } else {
    card.append(
      textBlock(
        "p",
        "Probabilities are heuristic until enough resolved samples exist.",
        "model-quality-probability-warning",
      ),
    );
  }
  const surfacedMetrics = [
    quality.sample_count,
    quality.sample_gate,
    quality.brier_score,
    quality.log_loss,
    quality.top_label_hit_rate,
  ].some(hasPayloadValue);
  if (!surfacedMetrics) {
    card.append(
      textBlock("p", "This summary lists no calibration metric: measured calibration begins once the sample gate is met.", "muted"),
    );
  }
  card.append(
    textBlock(
      "p",
      accepted
        ? "No profitability claim."
        : "Keep collecting samples; this is not reliability evidence and not profitability evidence.",
      "muted",
    ),
  );
  return card;
}

function renderModelQualitySection(synthesis = {}, accepted = null) {
  const calibrationMount = calibrationDiagnosticsMount();
  const calibrationContent = calibrationMount.querySelector(
    ".calibration-diagnostics-content",
  );
  void loadCalibrationDiagnostics().then((payload) => {
    calibrationContent?.replaceChildren(renderCalibrationDiagnostics(payload, accepted));
  });
  return section("Model Quality", [
    renderModelQuality(
      synthesis.model_quality_summary || {},
      synthesis.probability_interpretation || {},
      accepted,
    ),
    calibrationMount,
    renderModelQualityEducation(),
  ]);
}

// The kept checks of a live analysis: how its percentages read, and the checks in order. The
// older decision card, gate checks card, advisor explanation, scenario plan and future-quant block
// are retired from the default screen (the parity review, 2026-10-11): the decision view above
// carries the gate authority, and nothing here restates it in words of its own. A run without a
// decision synthesis (a reopened run) has no such section.
function renderDecisionSynthesis(synthesis, payload = {}) {
  const available =
    synthesis && typeof synthesis === "object" && Object.keys(synthesis).length > 0;
  if (!available) {
    return null;
  }
  return section("Decision", [
    renderProbabilityInterpretation(
      synthesis.probability_interpretation || {},
      synthesis.timeframe_role || {},
      payload,
    ),
    renderActionabilityStack(synthesis.actionability_stack, payload),
  ]);
}

// The decision view as the detail panel shows it: its headline and sentence, the gate authority
// (the summary, its framing, each active gate), its rows, then its notes. Every sentence is the
// backend's. The owner's UX card prints exactly what this draws (scripts/ux_comprehension).
// `said` names what stands elsewhere on the same screen, so that nothing is said twice: the
// `result` (headline, sentence and gates), and the `rest`: the save, and the stored method's
// percentages with what they are.
function renderDecisionViewSection(payload, view, said = {}) {
  const gates = gateViewOf(payload);
  const referenceDisplay =
    payload.reference_state?.display || payload.detail_view?.reference_state?.display;
  const referenceBlock = renderReferenceDisplay(referenceDisplay);
  return section("Decision view", [
    ...(said.result
      ? []
      : [
          textBlock("p", view.headline, "decision-headline"),
          textBlock("p", view.detail, "decision-detail"),
          ...gateFramingBlocks(gates),
          ...gateDetailList(gates),
        ]),
    keyValueTable(decisionViewRows(payload, view, said.rest ? "rest" : "all")),
    ...(said.rest
      ? []
      : [
          textBlock("p", view.range?.meaning || "", "muted"),
          // What the percentages are: the backend's sentence, where the view carries one.
          ...(backendText(view.range?.explanation)
            ? [textBlock("p", view.range.explanation, "muted")]
            : []),
          ...(referenceBlock ? [referenceBlock] : []),
        ]),
    textBlock("p", view.cost?.label || "", "muted"),
    listBlock(view.evidence?.limitations || []),
  ]);
}

function renderReferenceDisplay(display) {
  if (
    !display ||
    typeof display !== "object" ||
    typeof display.title !== "string" ||
    !display.title.trim()
  ) return null;
  const block = document.createElement("div");
  block.className = "reference-display";
  const title = document.createElement("strong");
  title.textContent = display.title;
  block.append(title);
  for (const key of ["count_line", "direction_line", "overlap_line", "honesty_line", "extended_line", "retention_line"]) {
    if (typeof display[key] !== "string" || !display[key].trim()) continue;
    const line = document.createElement("p");
    line.textContent = display[key];
    block.append(line);
  }
  return block;
}

// What a descriptive reference (BTC, ETH and others on 15m, 1H and 4H) says of itself, and its
// label; nothing for another method. How long the app holds it is said once in a detail: beside its
// save (drawSaveState).
function referenceWords(payload) {
  const { retention_line: held, ...rest } = payload.reference_state?.display ?? {};
  const display = renderReferenceDisplay(
    referenceHistoryLine(payload) ? rest : { ...rest, retention_line: held },
  );
  const label = backendText(payload.decision_brief?.uncalibrated_banner);
  return display ? [display, ...(label ? [textBlock("p", label)] : [])] : [];
}

function firstScreenOf(payload) {
  const screen = payload.first_screen;
  const view = decisionViewOf(payload);
  if (!view || screen?.schema !== "first-screen.v1") return null;
  const { data, no_trade: trade, old_chances: chances } = screen;
  const strings = (items) => Array.isArray(items) && items.every((item) => backendText(item));
  if (
    !data || !strings([data.label, data.word, data.text]) ||
    !["ok", "warn", "bad"].includes(data.tone)
  ) return null;
  if (trade !== null && (
    !trade || !strings([trade.headline, trade.framing]) ||
    !strings(trade.reason_lines) || !trade.reason_lines.length
  )) return null;
  if (chances !== null && (
    !chances ||
    !strings([chances.title, chances.headline, chances.source_line, chances.disclaimer]) ||
    !strings(chances.lines) || chances.lines.length !== 2 ||
    !Array.isArray(chances.rows) || chances.rows.length !== 3 ||
    !chances.rows.every((row) => strings(row) && row.length === 2)
  )) return null;
  const risk = payload.risk_line;
  if (risk != null) {
    const display = risk.display;
    if (
      risk.schema !== "risk-line.v1" || !["AVAILABLE", "UNAVAILABLE"].includes(risk.status) ||
      !display || !strings([display.title, display.line])
    ) return null;
    if (risk.status === "AVAILABLE" &&
        !strings([
          display.figure, display.caveat_line, display.honesty_line, display.validation_line,
        ])) return null;
    if (risk.status === "UNAVAILABLE" && display.figure !== undefined) return null;
  }
  return screen;
}

// The technical part of a detail: every section it always had, in the same order. `said` is what
// the detail says above it (renderDecisionViewSection).
function technicalSections(payload, detailView, said = {}) {
  // Raw JSON and Download JSON are the backend's response exactly as it was returned: nothing
  // the renderers need is ever added to it.
  const backendResponse = payload;
  // A saved run has no view; the backend built one from what the run stores when it was read
  // back, and the run's own block shows it (storedDetail).
  const saved = decisionViewOf(payload) ? null : savedRunViewOf(detailView);
  const display = payload.frontend_display || {};
  const dataQuality = payload.data_quality || {};
  const providerState = payload.provider_state || {};
  const gate = payload.gate_result || {};
  const details = detailView || {};
  // A reopened run's history row carries none of these rows' values. Where the view built from
  // its stored record holds one, the row shows it, as the run's own block does: in Overview, in
  // Gates, and for the data source, the live-data flag and the venue in the data sections below.
  // A row that repeats a value of the stored market-data block (the warnings, the symbol's
  // availability, the cross-provider values) shows the block's value; in Provider State it is left
  // out instead. The news rows that repeat a value of the stored news add-on state (its status,
  // its warnings and its influence mode) show that value, as News Add-on's table of it does; a
  // METRICS_ONLY run's "State" row still says news analysis was disabled, and with news analysis
  // on a record without that state reads "UNAVAILABLE", as before. A value none of these holds
  // (the data-quality status, age and failures; the provider's status and reason)
  // still reads "n/a". So does the news "Provider status" row, though that table shows a stored
  // list: utils/sanitize.py masks a provider's `last_failure_error_code` in the record, so the
  // stored list is not a copy of the one the row reads.
  const kept = saved || {};
  const keptMarket = storedMarketBlock(saved, details);
  const keptNews = storedNewsState(saved, details);
  const newsCopy =
    payload.analysis_mode === "METRICS_ONLY"
      ? "News analysis disabled for this run."
      : storedNewsValue(keptNews, payload.news_addon_state?.status, "status") || "UNAVAILABLE";

  const rawJson = document.createElement("details");
  rawJson.className = "raw-json";
  const summary = document.createElement("summary");
  summary.textContent = "Debug / Raw JSON";
  const pre = document.createElement("pre");
  pre.textContent = JSON.stringify(backendResponse, null, 2);
  rawJson.append(summary, pre);

  const view = decisionViewOf(payload);
  const accepted = acceptedViewOf(payload);
  const checksSection = renderDecisionSynthesis(payload.decision_synthesis, payload);

  return [
    ...(view ? [renderDecisionViewSection(payload, view, said)] : []),
    ...(checksSection ? [checksSection] : []),
    ...(payload.reference_state?.status === "SERVED" || saved?.reference
      ? []
      : [renderModelQualitySection(payload.decision_synthesis || {}, accepted)]),
    section("Overview", [
      downloadJsonButton(backendResponse),
      keyValueTable([
        ["Symbol", payload.normalized_symbol || payload.symbol || details.symbol],
        [
          "Timeframe",
          payload.timeframes?.timeframe_label || payload.timeframes?.primary || kept.timeframe_label,
        ],
        ["Horizon", payload.timeframes?.horizon_label || kept.horizon_label],
        ["Analysis mode", payload.analysis_mode],
        // The same value as the decision view's own row, under the same label.
        [dispositionLabel(view), display.disposition ?? kept.disposition],
        [
          "As of (Vietnam)",
          payload.as_of_utc ? formatVietnamTime(payload.as_of_utc) : payload.as_of_utc,
        ],
        ["As of UTC", payload.as_of_utc],
        ["Run ID", payload.run_id],
        ["Data source", keptValue(saved, display.data_source, kept.data?.data_source)],
        view
          ? ["Data", decisionDataText(view.data)]
          : ["Live data", keptValue(saved, display.is_live_data, kept.data?.is_live_data)],
        [
          // Storage's status when the analysis was requested. Whether the analysis was saved is its
          // save receipt, which can say otherwise: so this label says which of the two it is.
          "Storage when requested",
          persistenceStatusText(
            payload.debug?.persistence_status || details.debug_lite?.persistence_status,
          ),
        ],
      ]),
    ]),
    section("Gates", [
      keyValueTable([
        [
          gateTokenLabel("Gate action", "internal gate token", view),
          gate.action ?? kept.gate_action,
        ],
        [
          gateTokenLabel("Hard blocks", "internal gate tokens", view),
          gate.hard_blocks ?? kept.hard_blocks,
        ],
        ["Warnings", storedMarketValue(keptMarket, dataQuality.warnings, "warnings")],
      ]),
      objectTable(details.risk_detail),
    ]),
    section("Market Data Quality", [
      keyValueTable([
        ...(view ? [["Decision view", decisionDataText(view.data)]] : []),
        ["Status", dataQuality.status],
        ["Latest age seconds", dataQuality.latest_candle_age_seconds],
        ["Warnings", storedMarketValue(keptMarket, dataQuality.warnings, "warnings")],
        ["Failures", dataQuality.provider_failures],
        ["Data source", keptValue(saved, dataQuality.data_source, kept.data?.data_source)],
        ["Live data", keptValue(saved, dataQuality.is_live_data, kept.data?.is_live_data)],
      ]),
    ]),
    section("Provider State", [
      keyValueTable([
        ["Active provider", keptValue(saved, providerState.active_provider, kept.venue)],
        ["Status", providerState.status],
        ...providerCrossRows(providerState, keptMarket),
        ["Reason", providerState.cross_provider_reason],
      ]),
      objectTable(providerState.providers),
    ]),
    section("Market Data v2 / Provider Observability", [
      keyValueTable([
        [
          "Symbol availability",
          storedMarketValue(keptMarket, dataQuality.symbol_availability, "symbol_availability"),
        ],
        [
          "Cross-provider state",
          storedMarketValue(keptMarket, dataQuality.cross_provider_state, "cross_provider_state"),
        ],
        [
          "Fallback to single provider",
          storedMarketValue(
            keptMarket,
            dataQuality.fallback_to_single_provider,
            "fallback_to_single_provider",
          ),
        ],
        [
          "Disagreement bps",
          storedMarketValue(keptMarket, dataQuality.disagreement_bps, "disagreement_bps"),
        ],
      ]),
      objectTable(details.market_data_v2_detail || dataQuality.derived_market_metrics),
    ]),
    section("Quant Signals", [
      objectTable(details.metrics_detail),
      objectTable(details.liquidity_execution_detail),
    ]),
    section("News Add-on", [
      keyValueTable([
        ["State", newsCopy],
        ["Mode", payload.analysis_mode],
        ["Warnings", storedNewsValue(keptNews, display.news_warnings, "warnings")],
      ]),
      objectTable(details.news_detail),
    ]),
    section("News Authority / Macro & Micro Context", [
      keyValueTable([
        [
          "Influence mode",
          storedNewsValue(keptNews, payload.news_addon_state?.influence_mode, "influence_mode"),
        ],
        ["Influence", "0.0 advisory display only"],
        ["Provider status", payload.news_addon_state?.provider_status],
      ]),
      objectTable(details.news_detail?.news_evidence || payload.news_evidence),
      objectTable(details.news_detail?.macro_context || payload.macro_context),
      objectTable(payload.micro_news_context),
    ]),
    section("Debug / Raw JSON", [rawJson]),
  ];
}

// The page behind the sign-in is shown: what an earlier session left is gone first.
function enterWorkspace() {
  sessionGeneration += 1;
  clearOperatorData();
  loginPanel.hidden = true;
  workspace.hidden = false;
  decor.setMode("work");
  sessionStatus.textContent = "Ready";
  window.scrollTo({ top: 0 });
  showAddressCoins();
  void loadFollowedCoins();
}

async function restoreSession() {
  if (!(await loadSystemStatus())) {
    return false;
  }
  enterWorkspace();
  return true;
}

document.querySelector("#loginForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const code = new FormData(event.currentTarget).get("code");
  loginStatus.textContent = "";
  try {
    await api("/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ code }),
    });
    enterWorkspace();
    await loadSystemStatus();
  } catch (error) {
    loginStatus.textContent = loginFailureMessage(error?.status, error?.payload);
  }
});

function clearOperatorData() {
  clearOverview();
  clearBoard();
  closeRecord();
  for (const selector of ["#recentList", "#watchlistList", "#devResult"]) {
    document.querySelector(selector).replaceChildren();
  }
  document.querySelector("#recentStatus").textContent = "Recent analyses not loaded yet.";
  for (const selector of ["#recentSymbolFilter", "#recentTimeframeFilter", "#recentModeFilter"]) {
    document.querySelector(selector).value = "";
  }
  recentRuns = [];
  recentRunsSource = null;
  setFollowedCoins([]);
  calibrationDiagnosticsCache = null;
  calibrationDiagnosticsCachedAt = 0;
  calibrationDiagnosticsRequest = null;
}

function resetToLoggedOut() {
  if (document.querySelector("#whyBox").open) closeWhy();
  loginPanel.hidden = false;
  workspace.hidden = true;
  decor.setMode("login");
  sessionStatus.textContent = "Locked";
  loginStatus.textContent = "";
  document.querySelector("#accessCode").value = "";
  refreshReadyAt = 0;
  clearOperatorData();
  // An analysis that still runs belongs to the session that ended: the next one may start its own.
  analysisActive = false;
  updateStartButtons();
  updatePersistenceStatus("UNKNOWN");
  updateDevModeUx({ enabled: false, configured: false });
  showTab("board");
}

function handleSessionExpired(generation) {
  if (generation !== sessionGeneration) return;
  if (workspace.hidden) return;
  resetToLoggedOut();
  loginStatus.textContent = "Your session expired. Please sign in again.";
}

document.querySelector("#logoutButton").addEventListener("click", async () => {
  if (signingOut) return;
  let answered;
  signingOut = new Promise((done) => {
    answered = done;
  });
  try {
    await api("/v1/auth/logout", { method: "POST" });
    resetToLoggedOut();
  } catch (error) {
    if (error?.status === 401) {
      resetToLoggedOut();
      return;
    }
    sessionStatus.textContent = "Log out failed — you are still signed in.";
    // The line stands at the foot of the page, the button at its head.
    sessionStatus.scrollIntoView({ block: "center" });
  } finally {
    signingOut = null;
    answered();
  }
});

// ---- Choosing the coins: a pasted Radar message, a name typed in, the followed coins, the page's
// address. All of them only fill this list; nothing here asks for an analysis.
const maxCoins = 5;
let chosenCoins = [];
// The coins of the watchlist, offered under the button, and the stocks and gold of the message in
// the box. A press adds one while there is room; none is chosen by itself.
let followedCoins = [];
let radarOthers = [];

// The coins written as STRK/USDT or STRK-USDT in a text, in upper case, in order, each once. A name
// is 1 to 12 letters A-Z and digits, and never a piece of a longer word. (No look-behind in the
// expression: an older phone would refuse the whole script for one.)
function coinsFromRadarText(text) {
  const pairs =
    /(?:^|[^\p{L}\p{M}\p{N}_-])-*([A-Za-z0-9]{1,12})[/-][Uu][Ss][Dd][Tt](?![\p{L}\p{M}\p{N}_])/gu;
  const found = [...String(text ?? "").matchAll(pairs)].map((pair) => pair[1].toUpperCase());
  return [...new Set(found)];
}

// Radar lists stocks and gold in a table of their own under this heading. It ends at the notes, at
// the app's address, or at a line that begins with a sign (📡, 📊, 🔸, ⚠), and nowhere else: a line
// without a pair can be a row's note or the head of a column.
const radarTableHeading = "cổ phiếu và vàng";
const radarTableEnd = "lưu ý|mở các mã này|https?://";

// The names of a Radar message: `coins`, and `others` (stocks and gold). What stands in the table
// is `others`: those are offered and never chosen, so a coin that got in there by mistake is
// offered too. That is the safe side. A name in both places is a coin. Line breaks may have been
// lost on the way: the heading and the end begin a line here wherever they stand.
function radarNames(text) {
  const coins = [];
  const others = [];
  const heading = new RegExp(`^${radarTableHeading}`, "iu");
  const end = new RegExp(`^\\s*(?:${radarTableEnd}|\\p{So})`, "iu");
  let apart = false;
  const lines = String(text ?? "")
    .normalize("NFC")
    .replace(new RegExp(`${radarTableHeading}|${radarTableEnd}`, "giu"), "\n$&")
    .split(/\r\n|\r|\n/);
  for (const line of lines) {
    apart = heading.test(line) || (apart && !end.test(line));
    (apart ? others : coins).push(...coinsFromRadarText(line));
  }
  const found = new Set(coins);
  return { coins: [...found], others: [...new Set(others)].filter((name) => !found.has(name)) };
}

// Coins given as bare names, in the page's address or in the add field: separated by commas, spaces
// or +. BTC/USDT, BTC-USDT and BTCUSDT are the coin BTC; USDT alone stays what it is. Anything that
// is not a coin name is left out.
function coinsFromNames(text) {
  const names = String(text ?? "")
    .split(/[\s,+]+/)
    .map((name) => name.replace(/(.)[/-]?USDT$/i, "$1"))
    .filter((name) => /^[A-Za-z0-9]{1,12}$/.test(name));
  return [...new Set(names.map((name) => name.toUpperCase()))];
}

// `?coins=STRK,HOME` or `#coins=STRK,HOME`, read the same way; where both name coins, the part
// after # wins. URLSearchParams decodes, and leaves a broken encoding as it is: no coin name then.
function coinsFromAddress(search, hash) {
  const named = [String(hash || "").replace(/^#/, ""), search || ""].map((part) =>
    coinsFromNames(new URLSearchParams(part).get("coins")),
  );
  return named.find((coins) => coins.length) || [];
}

// The coins an address named are brought up once: when the page behind the sign-in is shown.
let addressCoinsToShow = false;

function showAddressCoins() {
  if (!addressCoinsToShow || workspace.hidden) return;
  addressCoinsToShow = false;
  showSlot();
  bringCoinsUp();
}

function takeCoinsFromAddress(search, hash) {
  const coins = coinsFromAddress(search, hash);
  if (!coins.length) return;
  setChosenCoins(coins, { left: coins.slice(maxCoins) });
  addressCoinsToShow = true;
  // A second link opened while another part is shown: the coins are on this one.
  if (!workspace.hidden && shownTab() !== "board") showTab("board");
  showAddressCoins();
}

// Both parts again, as at the start: Back from `#coins=…` brings the coins of `?coins=…`.
window.addEventListener("hashchange", () =>
  takeCoinsFromAddress(window.location.search, window.location.hash),
);

function radarStatusText(text, coins, others) {
  if (!String(text ?? "").trim()) return "";
  if (!coins.length) {
    return others.length
      ? "Tin này không có coin, chỉ có cổ phiếu hoặc vàng."
      : "Không thấy coin nào trong tin này. App tìm chữ dạng STRK/USDT.";
  }
  return coins.length > maxCoins
    ? `Tin có ${coins.length} coin. App chỉ lấy ${maxCoins} coin đầu.`
    : `App tìm thấy ${coins.length} coin (nhiều nhất ${maxCoins}).`;
}

function chosenCoin(coin, isNew) {
  const remove = pressable("", "✕", () => removeChosenCoin(coin));
  remove.setAttribute("aria-label", `Bỏ ${coin}`);
  const token = make("li", isNew ? "token" : "token kept", textBlock("span", coin), remove);
  token.setAttribute("data-keep-text", "");
  return token;
}

// Coins that one press adds to the list, in the place they are offered in.
function offerCoins(block, names) {
  const list = document.querySelector(`#${block}Tokens`);
  const offered = names.filter((name) => !chosenCoins.includes(name));
  document.querySelector(`#${block}`).hidden = !offered.length;
  list.replaceChildren(
    ...offered.map((name, at) => {
      const add = pressable("", `+ ${name}`, () => {
        if (chosenCoins.length >= maxCoins) return;
        setChosenCoins([...chosenCoins, name]);
        // The button that was pressed is gone: a keyboard goes on from the next one, or the list.
        const left = list.querySelectorAll("button");
        const next = left[Math.min(at, left.length - 1)];
        (next && !next.disabled ? next : document.querySelector("#tokens")).focus();
      });
      add.disabled = chosenCoins.length >= maxCoins;
      add.setAttribute("aria-label", `Thêm ${name}`);
      const token = make("li", "token offer", add);
      token.setAttribute("data-keep-text", "");
      return token;
    }),
  );
}

function drawOffers() {
  offerCoins("usual", followedCoins);
  offerCoins("others", radarOthers);
}

// `note` is what the add field has to say; `left` are the names there was no room for (the first
// ten of them are said: a link can name any number).
function setChosenCoins(coins, { note = "", left = [] } = {}) {
  const before = chosenCoins;
  chosenCoins = coins.slice(0, maxCoins);
  const full = chosenCoins.length === maxCoins;
  document
    .querySelector("#tokens")
    .replaceChildren(...chosenCoins.map((coin) => chosenCoin(coin, !before.includes(coin))));
  document.querySelector("#coinCount").textContent = `Đã chọn ${chosenCoins.length}/${maxCoins}`;
  document.querySelector("#coinInput").disabled = full;
  document.querySelector("#coinAddButton").disabled = full;
  const names = `${left.slice(0, 10).join(", ")}${left.length > 10 ? "…" : "."}`;
  const without = left.length ? ` Chưa lấy: ${names}` : "";
  document.querySelector("#coinNote").textContent = full
    ? `Đã đủ ${maxCoins} coin.${without}`
    : note;
  document.querySelector("#start").textContent = chosenCoins.length
    ? `Phân tích ${chosenCoins.length} coin`
    : "Phân tích";
  drawOffers();
  updateStartButtons();
}

function removeChosenCoin(coin) {
  const at = chosenCoins.indexOf(coin);
  setChosenCoins(chosenCoins.filter((name) => name !== coin));
  // The button that was pressed is gone: a keyboard goes on from the next one, or from the list.
  const list = document.querySelector("#tokens");
  const left = list.querySelectorAll("button");
  (left[Math.min(at, left.length - 1)] || list).focus();
}

// A paste, not typing. A phone's keyboard may put its clipboard in as one text of its own
// ("insertText"): a single input that brings a whole pair is no one's typing.
function isPaste(event) {
  if (event.inputType === "insertFromPaste") return true;
  return event.inputType === "insertText" && coinsFromRadarText(event.data).length > 0;
}

// Whether the page is laid out as on a phone, with its parts under the thumb (styles.css).
function onPhone() {
  return window.matchMedia?.("(max-width: 899px)")?.matches === true;
}

function scrollStyle() {
  const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
  return calm ? "auto" : "smooth";
}

// On a phone the coins found stand below the box, behind the keyboard: it is closed and they are
// brought up under the header. On a computer they are seen already, and nothing moves.
function bringCoinsUp() {
  if (!onPhone()) return;
  document.activeElement?.blur?.();
  document.querySelector("#coinCount").scrollIntoView({ behavior: scrollStyle(), block: "start" });
}

document.querySelector("#radarText").addEventListener("input", (event) => {
  const text = event.currentTarget.value;
  const { coins, others } = radarNames(text);
  radarOthers = others;
  document.querySelector("#radarSaid").textContent = radarStatusText(text, coins, others);
  if (!coins.length) {
    drawOffers();
    return;
  }
  setChosenCoins(coins);
  if (isPaste(event)) bringCoinsUp();
});

// The add field is a form of its own, so Enter (a phone's Go key too) adds the coin and can never
// start an analysis.
document.querySelector("#coinForm").addEventListener("submit", (event) => {
  event.preventDefault();
  const field = document.querySelector("#coinInput");
  if (!field.value.trim()) return;
  const coins = coinsFromNames(field.value);
  if (!coins.length) {
    setChosenCoins(chosenCoins, {
      note: "Tên coin chỉ gồm chữ không dấu và số, ví dụ STRK.",
    });
    return;
  }
  field.value = "";
  const wanted = [...new Set([...chosenCoins, ...coins])];
  setChosenCoins(wanted, { left: wanted.slice(maxCoins) });
});

// What the press will do, said under its button before it is pressed.
function drawStartHint() {
  const reads = document.querySelector("#news").value === "NEWS_ADDON" ? "có" : "không";
  document.querySelector("#startHint").textContent =
    `Bấm nút thì app mới phân tích: mỗi coin cả sáu khung giờ, ${reads} đọc tin tức.`;
}

document.querySelector("#news").addEventListener("change", drawStartHint);

document.querySelector("#start").addEventListener("click", () =>
  startOverview(chosenCoins, document.querySelector("#news").value),
);

// ---- The overview: up to five coins, each in its six timeframes. Its data only: the board draws it
// (startOverview, showOnBoard), and nothing here writes to the page.

// The backend's answers of the last overview, as they came: coin -> timeframe -> payload. A detail
// can go from one timeframe to another without asking for anything again.
const overviewPayloads = new Map();

function overviewPayload(coin, timeframe) {
  return overviewPayloads.get(coin)?.get(timeframe) ?? null;
}

const OVERVIEW_ASK_AGAIN_MS = 1000;
const OVERVIEW_GIVE_UP_MS = 90000;
// The backend's queue holds thirty-six saves: one overview of thirty, and one more coin.
const maxOverviewSavesPending = 6;

// The saves of the session's overviews. The backend works through them first in, first out, for up
// to half a minute after its answers: longer than a card asks for its receipt. So ONE walk asks for
// all of them, one at a time, in the order in which the answers came. A save that is settled is
// never asked for again; one that is PENDING is asked for again after a second. The walk ends when
// all are settled. What is still open ninety seconds after the last answer of its run is UNKNOWN.
// So is, at once, a save the backend does not know (404) or whose receipt makes no sense. No answer
// at all, because of the network or a server in trouble, says nothing of the save: it stays open
// and counts, and is asked for again. An analysis asked for again after its run has ninety seconds
// of its own.
function createOverviewSaves() {
  let saves = [];
  let analysing = 0;
  let walk = null;
  let waiters = [];
  let stopped = false;
  const isOpen = (save) => save.state === "PENDING";
  const wake = () => {
    const woken = waiters;
    waiters = [];
    for (const done of woken) done();
  };

  // Not done yet, as far as is known: open saves, and analyses whose save is still to come.
  const pending = () => analysing + saves.filter(isOpen).length;

  function counts(run, coin) {
    const mine = saves.filter((save) => save.run === run && save.coin === coin);
    const of = (state) => mine.filter((save) => save.state === state).length;
    return {
      saved: of("SAVED"),
      session: of("SESSION"),
      pending: of("PENDING"),
      failed: of("FAILED"),
      unknown: of("UNKNOWN"),
      not_retained: of("NOT_RETAINED"),
    };
  }

  // Tells the counts of every coin these saves belong to, once each.
  function tellCounts(changed) {
    const coins = new Map(changed.map((save) => [save.coin, save]));
    for (const { run, coin } of coins.values()) {
      run.tell(coin, null, { saves: counts(run, coin) });
    }
    wake();
  }

  function settle(changed, state) {
    for (const save of changed) save.state = state;
    tellCounts(changed);
  }

  // The state of one save; null for no answer.
  async function ask(save) {
    try {
      const state = saveReceiptState(await requestSaveReceipt(save), save.run_id);
      // A served reference is "saved" for as long as the app holds it, and no longer.
      return state === "SAVED" && save.session ? "SESSION" : (state ?? "UNKNOWN");
    } catch (error) {
      return error?.status === 404 || error?.status < 300 ? "UNKNOWN" : null;
    }
  }

  async function startWalk() {
    if (walk || stopped) return;
    const mine = { over: false, timer: null };
    walk = mine;
    for (let save = saves.find(isOpen); save; save = saves.find(isOpen)) {
      const state = await ask(save);
      if (mine.over) return;
      if (state === null || state === "PENDING") {
        // One receipt that is never answered does not keep the others from being asked for.
        if (state === null) saves.push(...saves.splice(saves.indexOf(save), 1));
        await new Promise((done) => {
          mine.timer = setTimeout(done, OVERVIEW_ASK_AGAIN_MS);
        });
      } else {
        settle([save], state);
      }
    }
    walk = null;
  }

  function endWalk() {
    if (!walk) return;
    walk.over = true;
    clearTimeout(walk.timer);
    walk = null;
  }

  // The last answer of a run has come: what is open ninety seconds from now is given up, even
  // behind a receipt request that never answers. Each save is given its time once.
  function limit(run) {
    if (stopped || !run.over) return;
    const last = saves.filter((save) => save.run === run && !save.limited);
    if (!last.length) return;
    for (const save of last) save.limited = true;
    setTimeout(() => {
      const open = last.filter(isOpen);
      if (stopped || !open.length) return;
      endWalk();
      settle(open, "UNKNOWN");
      void startWalk();
    }, OVERVIEW_GIVE_UP_MS);
  }

  return {
    pending,
    // The state of one analysis's save, or null for one this walk does not know.
    stateOf(runId) {
      return saves.find((save) => save.run_id === runId)?.state ?? null;
    },
    // A run and how it is told; what an earlier one has settled is forgotten.
    open(tell) {
      saves = saves.filter(isOpen);
      return { tell, over: false };
    },
    asked() {
      analysing += 1;
    },
    // `payload` is null for an analysis that was not made: it has no save.
    answered(run, coin, payload) {
      analysing -= 1;
      if (payload) {
        const state = payload.run_id ? "PENDING" : "UNKNOWN";
        const session = referenceHistoryLine(payload) !== null;
        const save = { run, coin, run_id: payload.run_id, session, state, limited: false };
        saves.push(save);
        tellCounts([save]);
        void startWalk();
      } else {
        wake();
      }
      limit(run);
    },
    // Every analysis of the run has been answered.
    close(run) {
      run.over = true;
      limit(run);
    },
    // Waits until no more than `most` are pending, and tells how many are as the number changes.
    async room(most, tell, left) {
      let told = null;
      while (!left() && pending() > most) {
        if (pending() !== told) {
          told = pending();
          tell(null, null, { waiting: told });
        }
        await new Promise((done) => waiters.push(done));
      }
    },
    wake,
    // The session has ended: nothing more is asked for, and no one is told.
    stop() {
      stopped = true;
      endWalk();
      wake();
    },
  };
}

let overviewSaves = createOverviewSaves();
// The run that may still ask and tell. Every other number is a run that was left.
let overviewRun = 0;
let overviewActive = false;
// What that run was started with, from its first analysis on: one of its analyses that failed can
// be asked for again.
let overviewLast = null;
// The press that waits until there is room for its saves, or null. Until it starts, the overview
// before is still the one that is told of its saves and can be asked again.
let overviewWait = null;

// The press that waits is given up: nothing of it was asked for, and the overview before stays
// exactly as it is. Another analysis may start.
function cancelOverviewWait() {
  if (!overviewWait) return;
  overviewWait = null;
  overviewSaves.wake();
  setAnalysisActive(false);
}

// The overview is left, and a press that waits for its turn with it. No further analysis is asked
// for, and what is still on its way is told to no one. Another analysis may start. The walk over
// the saves goes on: the backend goes on saving, and the next overview needs the number.
function leaveOverview() {
  cancelOverviewWait();
  overviewRun += 1;
  overviewLast = null;
  if (!overviewActive) return;
  overviewActive = false;
  setAnalysisActive(false);
}

// The session has ended: its overview is left, its answers are forgotten and the walk stops.
function clearOverview() {
  leaveOverview();
  overviewSaves.stop();
  overviewSaves = createOverviewSaves();
  overviewPayloads.clear();
}

// Analyses coin after coin, in the order given, the six timeframes of a coin at once. What it
// tells, as it comes:
// - onTile(coin, timeframe, { tile }), or { failed: { message, code, missing } };
// - onTile(coin, null, { refused }): no exchange knows the coin, which is one state of the coin;
// - onTile(coin, null, { saves }): how many of the coin's analyses are saved, held for this session
//   of the app only (`session`), pending, failed, unknown, not_retained, whenever that changes
//   (after the run has ended, too);
// - onTile(null, null, { waiting }): it has not started yet, because so many saves of the overview
//   before are not done. Thirty more would not fit beside them in the backend's queue;
// - onTile(null, null, { started: true }): it starts now, and the answers of the overview before
//   are gone.
// The overview before is left when this one starts, not when it is pressed.
// Resolves to DONE, to LEFT (also when the wait was given up), or at once to BUSY: another analysis
// is running, or another press waits.
async function runOverview(coins, analysisMode, onTile) {
  if (analysisActive) return "BUSY";
  const tellUnless = (over) => (...result) => {
    if (over()) return;
    try {
      onTile(...result);
    } catch (error) {
      // A tile that cannot be drawn stops no other one.
      console.error(error);
    }
  };
  const wait = {};
  const givenUp = () => overviewWait !== wait;
  overviewWait = wait;
  setAnalysisActive(true);
  const saves = overviewSaves;
  await saves.room(maxOverviewSavesPending, tellUnless(givenUp), givenUp);
  if (givenUp()) return "LEFT";
  overviewWait = null;
  overviewRun += 1;
  const number = overviewRun;
  const left = () => number !== overviewRun;
  const tell = tellUnless(left);
  overviewActive = true;
  overviewPayloads.clear();
  const run = saves.open(tell);
  const overview = { analysisMode, saves, run, tell, left };
  overviewLast = overview;
  tell(null, null, { started: true });
  try {
    for (const coin of [...new Set(coins)].slice(0, maxCoins)) {
      await analyseOverviewCoin(coin, overview);
      if (left()) return "LEFT";
    }
    return "DONE";
  } finally {
    saves.close(run);
    if (!left()) {
      overviewActive = false;
      setAnalysisActive(false);
    }
  }
}

async function analyseOverviewCoin(coin, overview) {
  overviewPayloads.set(coin, new Map());
  const refused = [];
  const requests = singleTimeframes.map(async (timeframe) => {
    const failed = await analyseOverviewTile(coin, timeframe, overview);
    if (failed?.code === "INVALID_SYMBOL") refused.push([timeframe, failed]);
    else if (failed) overview.tell(coin, timeframe, { failed });
  });
  await Promise.allSettled(requests);
  if (refused.length === singleTimeframes.length) {
    // There is nothing of this coin to ask for again.
    if (!overview.left()) overviewPayloads.delete(coin);
    overview.tell(coin, null, { refused: refused[0][1] });
  } else {
    for (const [timeframe, failed] of refused) overview.tell(coin, timeframe, { failed });
  }
}

// One analysis of an overview. Its answer is kept and told, and its save joins the walk. Returns
// null, or why there is none: { message, code, missing, chances }. `missing` is true when every
// exchange the backend asked has too few candles in this timeframe (a coin listed not long ago);
// `chances` are the three shares that the backend gives all the same, or null.
async function analyseOverviewTile(coin, timeframe, { analysisMode, saves, run, tell, left }) {
  let payload = null;
  let error = null;
  saves.asked();
  try {
    payload = await requestAnalysis(coin, analysisMode, timeframe);
  } catch (caught) {
    error = caught;
  }
  if (!payload || typeof payload !== "object") {
    saves.answered(run, coin, null);
    const { error: refusal, chances } = error?.payload?.detail ?? {};
    const { code = null, provider_state_snapshot: snapshot } = refusal ?? {};
    const reasons = Object.values(snapshot?.data_quality?.provider_failures ?? {});
    const missing =
      reasons.length > 0 && reasons.every((why) => String(why).startsWith("INSUFFICIENT_DATA"));
    const message = error?.message || "Analysis failed.";
    return { message, code, missing, chances: chancesOf(chances) };
  }
  if (!left()) overviewPayloads.get(coin)?.set(timeframe, payload);
  tell(coin, timeframe, { tile: tileOf(payload) });
  // Its save is under way whether or not anyone still looks at this overview.
  saves.answered(run, coin, payload);
  return null;
}

// Asks once more for ONE analysis of the overview that failed: the same coin, timeframe and way of
// reading the news. It tells as the run did, and its save is one more of that run's. Resolves to
// DONE (told: a tile, or failed again), to LEFT (the overview was left, or the session ended,
// before or in the middle: nothing is told), or at once, with nothing asked for, to BUSY (another
// analysis is running, the overview itself among them) or to NOTHING (there is an answer for it
// already, or it is none of this overview's).
async function askOverviewAgain(coin, timeframe) {
  if (analysisActive) return "BUSY";
  const overview = overviewLast;
  if (!overview) return "LEFT";
  const answers = overviewPayloads.get(coin);
  if (!answers || answers.has(timeframe) || !singleTimeframes.includes(timeframe)) return "NOTHING";
  overviewActive = true;
  setAnalysisActive(true);
  try {
    const failed = await analyseOverviewTile(coin, timeframe, overview);
    if (failed) overview.tell(coin, timeframe, { failed });
    return overview.left() ? "LEFT" : "DONE";
  } finally {
    if (!overview.left()) {
      overviewActive = false;
      setAnalysisActive(false);
    }
  }
}

const TILE_STATES = [
  "INVALID_OR_UNAVAILABLE_DATA",
  "NO_ACCEPTED_CLAIM",
  "ACCEPTED_FORECAST_CLAIM",
  "DIRECTIONAL_PERMISSION",
];
const TILE_INPUT_BLOCKS = ["EPISTEMIC_VOID", "PROVIDER_DEGRADED"];
const TILE_LAMPS = {
  liquidity: ["LIQUIDITY_NOT_VIABLE", "liquidity_state"],
  tail: ["TAIL_RISK_BREACH", "tail_risk_state"],
  cost: ["EXECUTION_COST_TOO_HIGH", "execution_realism"],
};

// The backend's NO_TRADE: the head it writes for a first screen or, where that screen is missing or
// cannot be read (it is optional: its builder may fail), the gates' own action, by the rule that
// the backend has for that head (first_screen.py): the gates block, their disposition is NO_TRADE,
// and no claim is accepted. Then it is the bare word, and stands nowhere without its label.
const GATE_WORD = "NO_TRADE";

function tradeWord(payload, trade) {
  if (trade === null) return null;
  const headline = backendText(trade?.headline);
  if (headline) return headline;
  const unclaimed = ["NO_ACCEPTED_CLAIM", "INVALID_OR_UNAVAILABLE_DATA"];
  const blocked = gateViewOf(payload)?.blocked === true;
  return blocked &&
    unclaimed.includes(decisionViewOf(payload).state) &&
    payload.frontend_display?.disposition === GATE_WORD
    ? GATE_WORD
    : null;
}

// What one tile of the overview shows: only what the backend sent, nothing worked out. Whatever is
// missing or not known here is null, and its lamps read "unmeasured": a neutral tile.
//
// `headline` is the backend's own word for the analysis, whatever its state.
// `skill_not_demonstrated` says whether that is one of the reasons the backend sent: false where it
// sent none that can be read, so a reason is never counted that was not given.
//
// A lamp is "warning" (that risk gate reports a measured finding), "unmeasured" (it could not be
// measured, or what was sent does not say), or "none". "none" means that this gate gives no
// warning. It never means that a coin is safe, and is never to be shown as if it did. Where the
// inputs were not enough, or their source was failing, the absence of a warning says nothing: no
// lamp reads "none" there.
function tileOf(payload) {
  const sent = payload && typeof payload === "object" ? payload : {};
  const view = decisionViewOf(sent);
  const state = TILE_STATES.includes(view?.state) ? view.state : null;
  const gates = gateViewOf(sent)?.blocks;
  const blocks = Array.isArray(gates) ? gates.filter((block) => backendText(block?.block)) : null;
  const risks = Object.values(TILE_LAMPS).map(([name]) => name);
  const system = (blocks ?? [])
    .map((block) => block.block)
    .filter((name) => name !== "SKILL_NOT_DEMONSTRATED" && !risks.includes(name));
  const judged = state && blocks && !system.some((name) => TILE_INPUT_BLOCKS.includes(name));
  const lamp = ([name, field]) => {
    const mine = blocks?.filter((block) => block.block === name) ?? [];
    if (mine.some((block) => block.kind === "RISK")) return "warning";
    const measured = judged && !mine.length && sent[field]?.status === "OK";
    return measured ? "none" : "unmeasured";
  };
  const { data, no_trade: trade } = sent.first_screen ?? {};
  return {
    run_id: sent.run_id ?? null,
    state,
    headline: backendText(view?.headline),
    data:
      backendText(data?.word) && backendText(data?.text)
        ? {
            word: data.word,
            tone: ["ok", "warn", "bad"].includes(data.tone) ? data.tone : null,
            text: data.text,
          }
        : null,
    no_trade: tradeWord(sent, trade),
    reference_close_utc: view?.time?.reference_close_utc ?? null,
    horizon_end_utc: view?.time?.horizon_end_utc ?? null,
    risk_line: tileRiskLine(sent.risk_line),
    blocks: boardDisplayOf(sent).blocks,
    age: boardDisplayOf(sent).age,
    chances: chancesOf(sent.chances),
    lamps: Object.fromEntries(
      Object.entries(TILE_LAMPS).map(([name, source]) => [name, lamp(source)]),
    ),
    skill_not_demonstrated: (blocks ?? []).some((one) => one.block === "SKILL_NOT_DEMONSTRATED"),
    system,
  };
}

// The three shares of one analysis, or of one that the backend refused (detail/chances.py), or null
// where it sent none that can be read. Every sentence, figure and width in it is the backend's.
// `age` is null where no candle had closed: then nothing in it speaks of a time.
function chancesOf(sent) {
  const texts = (...all) => all.every((text) => backendText(text));
  const { title, span_line: span, notices, source, tiles, half_line: half } = sent ?? {};
  if (
    sent?.schema !== "chances.v1" ||
    !texts(title, span, source?.line, half, sent.closing_line) ||
    !Array.isArray(notices) || !texts(...notices) ||
    !Array.isArray(tiles) || tiles.length !== 3 ||
    !tiles.every((tile) => texts(tile?.label, tile?.figure))
  ) return null;
  const { age, board: bar } = sent;
  const { widths, labels } = bar ?? {};
  const drawn =
    texts(bar?.title) &&
    Array.isArray(widths) && widths.length === 3 && widths.every(isShare) &&
    Array.isArray(labels) && labels.length === 3 && texts(...labels) &&
    isTime(bar.over_from_utc);
  const dated = isTime(age?.over_from_utc) && texts(sent.title_over, sent.span_line_over);
  return { ...sent, board: drawn ? bar : null, age: dated ? age : null };
}

const isTime = (utc) => Number.isFinite(Date.parse(utc ?? ""));
const isShare = (width) => Number.isFinite(width) && width >= 0;

// What the backend says for the board alone (board_display.py), read here and nowhere else: how
// many red blocks a cell gets (0 to 5), the sentence about the worst falls they were counted from,
// the example in money, what one day's figure does not say, and the times of that figure: the close
// its 24 hours count from, when it is old, when it is over. `blocks` is null where an answer came
// without them, as every stored run does.
function boardDisplayOf(payload) {
  const sent = payload?.board_display;
  if (sent?.schema !== "board-display.v1") {
    return { blocks: null, fallsLine: null, exampleLine: null, noteLine: null, age: null };
  }
  const { falls, example, age } = sent;
  const times = [age?.from_utc, age?.old_from_utc, age?.over_from_utc];
  const count = falls?.blocks;
  return {
    blocks: Number.isInteger(count) && count >= 0 && count <= 5 ? count : null,
    fallsLine: backendText(falls?.line),
    exampleLine: backendText(example?.line),
    noteLine: backendText(sent.loss_note),
    age: times.every(isTime) ? age : null,
  };
}

// The 24-hour loss line (4H only): the figure, never without the sentence that it is not
// validated; or, where the backend gives no figure, its own sentence.
function tileRiskLine(risk) {
  const display = risk?.display;
  if (risk?.status === "AVAILABLE") {
    return backendText(display?.figure) && backendText(display?.validation_line)
      ? { figure: display.figure, validation_line: display.validation_line }
      : null;
  }
  return risk?.status === "UNAVAILABLE" && backendText(display?.line)
    ? { line: display.line }
    : null;
}

// ---- The page's own words on the board and in an open detail, together. The owner approved the
// drawing's on 2026-12-29 (points 1, 4 and 6 of that ruling), and on the same day all those of the
// council's last list (CAU_MOI_UCPE_20261229). A sentence of the backend is never one of these, and
// never replaced by one.
const BOARD_WORDS = {
  // The part that stays in sight: NO_TRADE stands there, once, and in every detail. The second
  // sentence is for a board on which some timeframes have no result: "15 of 24 are NO_TRADE" was
  // read as if the rest could be traded.
  verdict: "Chỉ đo rủi ro",
  verdictElse: ["Kết quả chung", "Không có kết quả nào"],
  reason: "app không báo mua hay bán, vì chưa có bằng chứng app đoán đúng hướng giá.",
  reasonSome: [
    "app không báo mua hay bán.",
    "khung giờ trong đó vì chưa có bằng chứng app đoán đúng hướng giá.",
  ],
  reasonAll:
    "app không báo mua hay bán với bất kỳ coin nào, vì chưa có bằng chứng app đoán đúng hướng giá.",
  noResult: "khung giờ chưa có kết quả:",
  // Beside a coin: the backend's loss figure in one sentence, how often such a day comes, and the
  // label the figure never stands without; or that there is no figure.
  loss: ["24 giờ tới có thể mất ", "hơn "],
  lossOften: "Khoảng 20 ngày có 1 ngày như vậy.",
  lossTag: "App chưa kiểm chứng.",
  // Beside every coin with a figure, and under the backend's sentence in the 4-hour detail:
  // beside some coins only, it made the others look safe. legendRadar explains it under the
  // board. Both are the words of the council's round 13; this one was chosen by the council
  // (ADDENDUM_13B) after nine readers. The owner decides them with the release.
  lossRadar: "Nếu Radar vừa nêu coin này, ngày như vậy có thể đến thường xuyên hơn.",
  noLoss: "24 giờ tới có thể mất: app không tính được",
  noLossHere: "Lần phân tích này không có số cho 24 giờ tới.",
  // From the next close of a 4-hour candle the figure is old: after "từ" stands from when. Three
  // sentences (this one, lossOldMore, thin) are later than the owner's list and are decided with
  // the release: readers drew a wrong sum from the ones before them. Here it was "Số cũ, 24 giờ từ
  // 11:00: hơn 16,0%".
  lossOld: ["Số cũ từ", "có thể mất "],
  // Between lossOften and lossTag while the figure is old; before, those two stood alone.
  lossOldMore: "Nếu giá đã giảm, đừng trừ vào số này.",
  from: "24 giờ tính từ",
  aged: ["Các số này", "số của", "tính từ", "nay đã cũ. Đừng dùng cho lúc này."],
  // Once the 24 hours are over, in the figure's place. Between the two stands when.
  lossOver: ["Số này đã hết hạn lúc", "Phân tích lại để xem số mới."],
  past: "Cú giảm quá mạnh trước đây, chỉ trong:",
  // Before: "chưa thấy". Nine of nine readers took it for "has never fallen hard"; the measure only
  // says that the gate's level was not passed.
  noWarning: "chưa tới\nmức đỏ",
  unmeasured: "chưa\nđo được",
  tap: "Bấm khung giờ để xem kỹ",
  // An analysis without a NO_TRADE: in its cell, on two lines; in the coin's own line; after a
  // number, alone (`count`) or in the list of what has no result (`why`). `app` is a state of the
  // app itself: it says nothing of the coin.
  EPISTEMIC_VOID: { cell: "thiếu\ndữ liệu", line: "Thiếu dữ liệu", count: "thiếu dữ liệu" },
  PROVIDER_DEGRADED: {
    cell: "sàn\ntrục trặc",
    line: "Sàn trục trặc",
    count: "có sàn trục trặc",
    why: "do sàn trục trặc",
  },
  KILL_SWITCH: {
    cell: "chưa có\nkết quả",
    app: "app đang dừng khẩn cấp",
    count: "đang dừng khẩn cấp",
  },
  SHELTER_MODE_BLOCK: {
    cell: "chưa có\nkết quả",
    app: "app đang ở chế độ bảo vệ",
    count: "ở chế độ bảo vệ",
  },
  notTheCoin: ["Không phải tin về coin:", "Số % ở trên vẫn đo từ giá như thường."],
  // `failing` stands in the cell while a run goes on: it cannot be asked for again yet. In the
  // coin's own part a failure has its reason, and no words of the page.
  failing: "lỗi",
  failed: { cell: "lỗi,\nthử lại", count: "chưa phân tích được" },
  other: { cell: "xem\nchi tiết", line: "Xem chi tiết", count: "cần xem chi tiết" },
  running: { cell: "…", line: "Đang phân tích", count: "đang phân tích" },
  // Before: "Có thể khó mua bán sát giá ở cả 6 khung giờ (thanh khoản không đạt)."
  thin: ["Nếu mua hoặc bán, giá thật có thể kém hơn giá đang thấy", "thanh khoản không đạt"],
  thinUnknown: "Chưa đo được thanh khoản",
  // What the figure and the red of the cells leave out, over the cells and under the board. The
  // last sentence, and legendShares, only while the three shares of a coin are on the board.
  intro:
    "Một ngày có thể mất hơn mức này, nhiều ngày có thể mất hơn nữa. Đây không phải điểm cắt " +
    "lỗ. Vạch đỏ là độ mạnh, không phải số lần.",
  introShares: "Lên và xuống bằng nhau vì app chưa biết hướng.",
  legendBlocks:
    "Vạch đỏ chỉ hiện khi mức giảm đo được vượt ngưỡng của app, tối đa 5 vạch; nhiều vạch là " +
    "vượt xa hơn. Mỗi khung giờ có ngưỡng riêng: 3 vạch ở 1 giờ có thể là cú giảm nhỏ hơn 1 " +
    "vạch ở 1 ngày. Vạch đỏ thường dựa trên trung bình hai nến yếu nhất, riêng khung tháng chỉ " +
    "xét một nến; không có vạch vẫn có thể từng giảm mạnh. Đây là chuyện đã xảy ra, không phải " +
    "dự báo.",
  // Only while a bolt is on the board: the gate warned, and the backend sent no number of blocks.
  // That happens when it could not build its board display for that analysis, or with demo prices.
  legendBolt: "Tia chớp đỏ cũng là vượt ngưỡng, nhưng lần này không có số vạch.",
  legendShares:
    "Thanh chia ba phần là khả năng: sau 24 giờ giá cao hơn, gần như bằng, hay thấp hơn lúc đầu. " +
    "Nó không nói giá đổi bao nhiêu. Lên và xuống bằng nhau vì app chưa biết hướng nào dễ xảy ra " +
    "hơn.",
  legendLoss:
    "Mức có thể mất là ước tính ở khung 4 giờ cho 24 giờ, tính từ lúc cây nến 4 giờ gần nhất " +
    "đóng, và chỉ nói về một ngày. Những ngày khác vẫn có thể lỗ; có ngày lỗ gấp nhiều lần mức " +
    "này. Những ngày giảm mạnh có thể đến liền nhau, nên giữ lâu có thể mất nhiều hơn hẳn số " +
    "này. " +
    // Whole on one line: the smoke check of a release looks for it in this file.
    "Not validated by UCPE (UCPE chưa kiểm chứng).",
  legendRadar:
    "Dòng về Radar đứng cạnh mọi coin, vì app không biết chắc Radar có vừa nêu coin đó không. " +
    "Chữ “thường xuyên hơn” lấy từ một lần đếm trên giá cũ của những coin được chọn gần giống " +
    "cách Radar chọn, không phải từ tin nhắn Radar thật; không ai biết sắp tới ngày như vậy đến " +
    "thường xuyên cỡ nào.",
  legendOrder:
    "Số nhỏ, ít vạch vẫn chưa chắc an toàn. Mỗi số tính riêng cho một coin. Nhiều coin có thể " +
    "cùng giảm mạnh trong một ngày; bảng này không tính mức lỗ của tất cả cộng lại. Xếp theo " +
    "thứ tự bạn nhập, không phải xếp hạng. Bảng này không nói nên mua coin nào. Mọi giờ là giờ " +
    "Việt Nam.",
  // In a detail; the second line in the five timeframes that have no loss figure of their own.
  lossElsewhere: [
    "24 giờ tới",
    "Mức có thể mất trong 24 giờ tới: xem ở khung 4 giờ.",
    "Xem khung 4 giờ",
  ],
  lossGone: "Con số cũ đã quá 24 giờ, app không hiện nữa.",
  data: "Thanh khoản, chi phí, dữ liệu",
  spread: "Chênh giá mua/bán",
  depth: "Tiền chờ ở 5 mức giá tốt nhất, bên ít hơn",
  cost: "Tổng chi phí mua rồi bán",
  // In the list, where the whole sentence of the save stands under it.
  saveSession: "Chỉ lưu tạm",
  saveUnsure: "Chưa xác nhận",
  // The state in the backend's word, and the good one in the page's: "TỐT" was read as praise of
  // the coin.
  quality: "Dữ liệu khung này:",
  qualityGood: "Dữ liệu giá khung này: KHÔNG THIẾU.",
  // Over the figures of the method behind the gates and the scoring, wherever they still stand.
  oldFormula: "Công thức cũ: chỉ dùng cho các cổng an toàn và phần chấm điểm",
  // The sheet behind "Vì sao?".
  whyTitle: "Vì sao coin nào cũng NO_TRADE?",
  // Where an analysis that was judged is something else.
  whyTitleSome: "Vì sao app không báo mua hay bán?",
  whyReason:
    "Trên dữ liệu 2021–2024, chưa có bằng chứng app đoán hướng giá tốt hơn tung đồng xu. Vì vậy, " +
    "app không báo mua hay bán. Cần thêm dữ liệu để kiểm tra lại. Chưa có ngày hẹn.",
  whyUseTitle: "Vậy bảng này để làm gì?",
  whyUse:
    "Để biết mỗi coin có thể làm bạn mất bao nhiêu trong một ngày giảm mạnh, và nó đã từng giảm " +
    "quá mạnh chưa. Bảng này không cho biết bỏ bao nhiêu tiền là an toàn.",
};

// ---- The board: one band for each coin, in the order the coins were entered, six cells in a band.
// It shows what the overview's data tells it and counts what it shows. It works nothing else out,
// and no colour, size or place tells one coin from another.
const FRAME_NAMES = {
  "15m": "15 phút",
  "1H": "1 giờ",
  "4H": "4 giờ",
  "1D": "1 ngày",
  "1W": "1 tuần",
  "1M": "1 tháng",
};
// The system blocks with short words of their own (BOARD_WORDS).
const SYSTEM_STATES = ["EPISTEMIC_VOID", "PROVIDER_DEGRADED", "KILL_SWITCH", "SHELTER_MODE_BLOCK"];

// The board on the page, or null: how it reads the news, when it was done (null while it runs), and
// for each coin its answers (`cells`: timeframe -> { tile } or { failed }; one that is missing is
// still being analysed), how many of its analyses are saved, and the elements that show it.
let board = null;
// The cell whose detail is open, or null: its coin, its timeframe, its payload and the detail.
let openCell = null;
// Whether the slot was hidden when a press began to wait; null while no press waits.
let slotBeforeWait = null;

// "ở khung 1 giờ, 4 giờ", or "ở cả 6 khung giờ".
function namesOf(timeframes) {
  if (timeframes.length === singleTimeframes.length) return "cả 6 khung giờ";
  return `khung ${timeframes.map((timeframe) => FRAME_NAMES[timeframe]).join(", ")}`;
}

// 09:06 ngày 29/12, in Vietnam; with the year where it is not this one. Null for no instant.
function vietnamMoment(value) {
  const parts = vietnamTimeParts(value);
  if (!parts) return null;
  const year = parts.year === vietnamTimeParts(new Date()).year ? "" : `/${parts.year}`;
  return `${parts.hour}:${parts.minute} ngày ${Number(parts.day)}/${Number(parts.month)}${year}`;
}

// ---- A press: the wait for room, the start, and what comes

async function startOverview(coins, analysisMode) {
  if (analysisActive || !coins.length) return;
  const next = {
    analysisMode,
    ended: null,
    retold: null,
    bands: new Map(
      [...new Set(coins)]
        .slice(0, maxCoins)
        .map((coin) => [coin, { cells: new Map(), refused: null, saves: null, nodes: null }]),
    ),
  };
  const result = await runOverview(coins, analysisMode, (coin, timeframe, told) =>
    showOnBoard(next, coin, timeframe, told),
  );
  if (result !== "DONE" || board !== next) return;
  next.ended = new Date();
  startCooldown();
  drawBoard();
}

function showOnBoard(next, coin, timeframe, told) {
  if (told.waiting) {
    showWaiting(told.waiting);
    return;
  }
  if (told.started) {
    showNewBoard(next);
    return;
  }
  const band = next.bands.get(coin);
  if (board !== next || !band) return;
  if (told.saves) {
    band.saves = told.saves;
    drawState();
    drawSaveState();
    return;
  }
  if (told.refused) {
    band.refused = told.refused;
    drawRefusedBand(coin);
  } else {
    band.cells.set(timeframe, told);
    if (board.ended && (told.tile || told.failed?.chances)) board.retold = new Date();
    drawBand(coin);
    if (timeframe === "4H") drawLossPart(coin);
  }
  drawCounts();
}

// The backend is still saving the overview before. Its board stays as it is, whole, until this one
// starts; "Bỏ" takes the press back, and the slot is then as it was.
function showWaiting(count) {
  if (slotBeforeWait === null) {
    slotBeforeWait = slot.hidden;
    slot.hidden = true;
    window.scrollTo({ top: 0, behavior: scrollStyle() });
  }
  document.querySelector("#waiting").hidden = false;
  document.querySelector("#waitingSaid").textContent =
    `Đang chờ lưu xong lần phân tích trước, còn ${count} khung giờ. Xong thì app phân tích.`;
}

function hideWaiting() {
  document.querySelector("#waiting").hidden = true;
  document.querySelector("#waitingSaid").textContent = "";
  slotBeforeWait = null;
}

document.querySelector("#cancelWait").addEventListener("click", () => {
  const before = slotBeforeWait;
  cancelOverviewWait();
  hideWaiting();
  if (before !== null) slot.hidden = before;
  drawSlotButton();
  document.querySelector(slot.hidden ? "#change" : "#start").focus();
});

function showNewBoard(next) {
  hideWaiting();
  closeDetail();
  slot.hidden = true;
  drawSlotButton();
  board = next;
  document.querySelector("#board").hidden = false;
  document
    .querySelector("#bands")
    .replaceChildren(...[...board.bands.keys()].map((coin) => newBand(coin)));
  drawBoard();
  window.scrollTo({ top: 0, behavior: scrollStyle() });
}

// The session has ended, or the last coin was taken away: the page is as it was before a press.
function clearBoard() {
  hideWaiting();
  closeDetail();
  board = null;
  checkLossAge();
  document.querySelector("#board").hidden = true;
  document.querySelector("#bands").replaceChildren();
  showSlot();
  updateAgainButton();
}

function showSlot() {
  if (slotBeforeWait !== null) return;
  slot.hidden = false;
  drawSlotButton();
}

function drawSlotButton() {
  document.querySelector("#change").setAttribute("aria-expanded", String(!slot.hidden));
}

document.querySelector("#change").addEventListener("click", () => {
  if (slotBeforeWait !== null) return;
  slot.hidden = !slot.hidden;
  drawSlotButton();
  if (!slot.hidden) window.scrollTo({ top: 0, behavior: scrollStyle() });
});

function analyseAgain() {
  if (board && Date.now() >= refreshReadyAt) {
    void startOverview([...board.bands.keys()], board.analysisMode);
  }
}

for (const button of ["#again", "#againHere"]) {
  document.querySelector(button).addEventListener("click", analyseAgain);
}

// ---- The elements of a band

function newBand(coin) {
  const cells = new Map(singleTimeframes.map((timeframe) => [timeframe, newCell(coin, timeframe)]));
  const row = make("div", "cells", ...cells.values());
  row.setAttribute("role", "tablist");
  row.setAttribute("aria-label", `${coin}: chọn khung giờ`);
  row.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    const all = [...cells.values()];
    const at = all.indexOf(document.activeElement);
    if (!step || at < 0) return;
    event.preventDefault();
    all[(at + step + all.length) % all.length].focus();
  });
  const loss = make("p", "loss");
  const note = make("p", "note");
  const shares = make("div", "odds");
  shares.hidden = true;
  const line = make("p", "odd");
  const fails = make("div", "fails");
  const past = textBlock("p", BOARD_WORDS.past, "past");
  const name = coinName(coin);
  const band = make("article", "band", name, loss, note, shares, past, row, line, fails);
  board.bands.get(coin).nodes = { band, loss, note, shares, cells, row, line, fails };
  return band;
}

// A name is never translated: a coin can be called BLOCK or DATA.
function coinName(text) {
  const name = textBlock("h3", text, "name");
  name.setAttribute("data-keep-text", "");
  return name;
}

function newCell(coin, timeframe) {
  const cell = pressable("cell", "", () => pressCell(coin, timeframe));
  cell.id = `cell-${coin}-${timeframe}`;
  cell.setAttribute("role", "tab");
  cell.setAttribute("aria-selected", "false");
  return cell;
}

// ---- What the backend said, drawn

function drawBoard() {
  for (const [coin, band] of board.bands) if (!band.refused) drawBand(coin);
  drawCounts();
}

function drawBand(coin) {
  for (const timeframe of singleTimeframes) drawCell(coin, timeframe);
  drawLoss(coin);
  drawShares(coin);
  drawLine(coin);
}

// What depends on all the cells together.
function drawCounts() {
  drawState();
  drawVerdict();
  drawFrameButtons();
  drawLegend();
  updateAgainButton();
  const retry = openCell?.detail.querySelector(".retry");
  if (retry) retry.disabled = !canAskAgain();
  checkLossAge();
}

// The one state a cell is in: running, failed, NO_TRADE (only when the backend sent one), the first
// of its system blocks where that has words of its own, or `other`, which leads to the detail. An
// analysis that was not made because the exchange has too few candles lacks data, like one whose
// inputs were not enough: asking for it again changes nothing.
function cellState(answer) {
  if (!answer) return "running";
  if (answer.failed) return answer.failed.missing ? "EPISTEMIC_VOID" : "failed";
  if (answer.tile.no_trade) return "NO_TRADE";
  const [first] = answer.tile.system;
  return SYSTEM_STATES.includes(first) ? first : "other";
}

// A failed analysis can be asked for again once the run is over and nothing else runs.
function canAskAgain() {
  return Boolean(board?.ended) && !analysisActive;
}

function drawCell(coin, timeframe) {
  const { cells, nodes } = board.bands.get(coin);
  const cell = nodes.cells.get(timeframe);
  const answer = cells.get(timeframe);
  const state = cellState(answer);
  const opens = Boolean(answer?.failed?.chances);
  const waits = state === "running" || (state === "failed" && !opens && !canAskAgain());
  cell.classList.toggle("busy", state === "running");
  cell.classList.toggle("thin", answer?.tile?.lamps.liquidity === "warning");
  if (waits) cell.setAttribute("aria-disabled", "true");
  else cell.removeAttribute("aria-disabled");
  cell.setAttribute("aria-label", cellLabel(coin, timeframe, answer, state));
  cell.replaceChildren(FRAME_NAMES[timeframe], ...cellInside(state, answer?.tile, opens));
}

// What stands in a cell under its timeframe, always a sign or a word and never nothing: the red
// blocks of the backend where it warns of an extreme fall, "chưa tới mức đỏ" where it does not,
// words for what is missing. A failed analysis that `opens` has a detail: it is asked for again
// there.
function cellInside(state, tile, opens = false) {
  const words = BOARD_WORDS[state]?.cell;
  if (state === "running") return [textBlock("span", words, "none")];
  if (state === "failed") {
    const next = canAskAgain() ? words : BOARD_WORDS.failing;
    return [textBlock("span", opens ? BOARD_WORDS.other.cell : next, "lack")];
  }
  const tail = tile?.lamps.tail;
  const inside = tail === "warning" ? [tile.blocks ? redBlocks(tile.blocks) : bolt()] : [];
  if (state !== "NO_TRADE") {
    return [...inside, textBlock("span", words, state === "other" ? "lack plain" : "lack")];
  }
  if (tail === "unmeasured") inside.push(textBlock("span", BOARD_WORDS.unmeasured, "lack"));
  if (tail === "none") {
    // Without the backend's word on the falls nothing is said of them here: the detail has it all.
    const told = tile.blocks !== null;
    inside.push(
      told
        ? textBlock("span", BOARD_WORDS.noWarning, "none")
        : textBlock("span", BOARD_WORDS.other.cell, "lack plain"),
    );
  }
  return inside;
}

// How many blocks is the backend's word; whether there is one at all is its gate's.
function redBlocks(count) {
  const blocks = make("span", "blocks", ...Array.from({ length: count }, () => make("i")));
  blocks.setAttribute("aria-hidden", "true");
  return blocks;
}

// In the blocks' place where an analysis came without their number.
function bolt() {
  const sign = textBlock("b", "\uE002", "bolt");
  sign.setAttribute("aria-hidden", "true");
  return sign;
}

const LAMP_WORDS = {
  tail: {
    warning: "có cảnh báo biến động cực mạnh",
    unmeasured: "chưa đo được biến động",
    none: "không có cảnh báo biến động cực mạnh, nhưng không có nghĩa là an toàn",
  },
  liquidity: {
    warning: "có cảnh báo thanh khoản",
    unmeasured: "chưa đo được thanh khoản",
    none: "không có cảnh báo thanh khoản",
  },
  cost: {
    warning: "có cảnh báo chi phí mua bán",
    unmeasured: "chưa tính được chi phí mua bán",
    none: "không có cảnh báo chi phí mua bán",
  },
};

function inOneLine(words) {
  return words.replaceAll("\n", " ");
}

// What a screen reader says of a cell: the coin, the timeframe, the result in the backend's words,
// and the state of every lamp.
function cellLabel(coin, timeframe, answer, state) {
  const which = `${coin}, ${FRAME_NAMES[timeframe]}`;
  if (state === "running") return `${which}: đang phân tích`;
  if (state === "failed") {
    const next = answer.failed.chances
      ? `, ${inOneLine(BOARD_WORDS.other.cell)}`
      : canAskAgain()
        ? ", chạm để thử lại"
        : "";
    return `${which}: ${BOARD_WORDS.failed.count}${next}`;
  }
  if (answer.failed) return `${which}: ${inOneLine(BOARD_WORDS[state].cell)}`;
  const { tile } = answer;
  const headline = tile.headline && (vietnameseText(tile.headline) ?? tile.headline);
  const system = tile.system
    .filter((name) => SYSTEM_STATES.includes(name))
    .map((name) => BOARD_WORDS[name].app ?? inOneLine(BOARD_WORDS[name].cell));
  const lamps = Object.entries(LAMP_WORDS).map(([lamp, words]) => words[tile.lamps[lamp]]);
  if (tile.lamps.tail === "warning" && tile.blocks) {
    lamps[0] += `, ${tile.blocks} vạch, nhiều nhất là 5`;
  }
  const label = vietnameseText(dispositionLabel(null));
  const trade = tile.no_trade === GATE_WORD ? `${label}: ${GATE_WORD}` : tile.no_trade;
  const result = trade ?? headline ?? inOneLine(BOARD_WORDS.other.cell);
  return `${which}: ${[result, ...system, ...lamps].join("; ")}`;
}

// The backend's loss figure in one sentence beside the coin; under it how often such a day comes,
// the label the figure never stands without, and, on a line of its own, what may hold for a coin
// that Radar has just named. Where the backend has no figure, its own sentence, and none of these.
// It comes with the 4-hour analysis. An old figure says from when it is, and never "24 giờ tới";
// one that is over is shown no more. The sentences under the figure stand there from the start,
// while it is still "…": they add nothing to a band's height when its answer comes.
function drawLoss(coin) {
  const { cells, nodes } = board.bands.get(coin);
  const answer = cells.get("4H");
  const tile = answer?.tile;
  const risk = tile?.risk_line;
  const stage = lossStage(tile);
  board.bands.get(coin).lossStage = stage;
  const figure = answer ? risk?.figure : "…";
  nodes.band.classList.toggle("bare", !figure || stage === "over");
  nodes.band.classList.toggle("old", stage === "old");
  if (stage === "over") {
    nodes.loss.replaceChildren();
    nodes.note.textContent = overWords(tile);
    return;
  }
  if (figure) {
    const old = stage === "old";
    const [lead, more] = BOARD_WORDS.loss;
    nodes.loss.replaceChildren(
      old ? `${oldWords(tile)}: ${BOARD_WORDS.lossOld[1]}` : lead,
      make("span", "", more, textBlock("b", figure)),
    );
    nodes.note.replaceChildren(
      textBlock("span", BOARD_WORDS.lossOften),
      " ",
      ...(old ? [textBlock("span", BOARD_WORDS.lossOldMore), " "] : []),
      textBlock("span", BOARD_WORDS.lossTag),
      " ",
      textBlock("span", BOARD_WORDS.lossRadar, "radar"),
    );
    return;
  }
  nodes.loss.textContent = BOARD_WORDS.noLoss;
  nodes.note.textContent = risk?.line ?? noLossWords(answer);
}

// The three shares beside a coin: `board` of the block that came with its 4-hour analysis, or with
// the refusal of it. They leave with the loss figure, and without one at the time the backend
// names. Null where nothing of them is to be shown.
function sharesOf(coin) {
  const answer = board.bands.get(coin).cells.get("4H");
  const shares = (answer?.tile ?? answer?.failed)?.chances?.board;
  if (!shares || lossStage(answer.tile) === "over") return null;
  return Date.now() < Date.parse(shares.over_from_utc) ? shares : null;
}

// Whether the shares that stand beside a coin are old: as its loss figure is, by the same times.
function sharesOld(coin) {
  const stage = ageStage(agedTile(board.bands.get(coin).cells.get("4H")));
  return Boolean(stage) && stage !== "fresh" && Boolean(sharesOf(coin));
}

// One bar in three parts, as wide as the backend says, over its three labels: a share of a bar was
// read as a chance, "lên 47%" alone as a rise of 47%. Old shares are grey, and say so themselves
// where no loss figure stands over them that does.
function drawShares(coin) {
  const band = board.bands.get(coin);
  const place = band.nodes.shares;
  const shares = sharesOf(coin);
  const answer = band.cells.get("4H");
  const old = sharesOld(coin);
  band.sharesOld = old;
  place.hidden = !shares;
  const borrowed = backendText(shares?.borrowed);
  place.classList.toggle("lent", Boolean(borrowed) || old);
  if (!shares) {
    place.replaceChildren();
    return;
  }
  const parts = shares.widths.map((width) => {
    const part = make("i");
    part.style.flexGrow = String(width);
    return part;
  });
  const cut = make("span", "cut", ...parts);
  cut.setAttribute("role", "img");
  cut.setAttribute("aria-label", shares.labels.join(", "));
  const since = old && !answer.tile?.risk_line?.figure ? oldWords(agedTile(answer)) : null;
  place.replaceChildren(
    make(
      "em",
      "",
      shares.title,
      borrowed && textBlock("strong", borrowed, "borrowed"),
      since && ". ",
      since && textBlock("strong", `${since}.`, "borrowed"),
    ),
    cut,
    ...shares.labels.map((label) => {
      const at = label.lastIndexOf(" ") + 1;
      return make("span", "", label.slice(0, at), textBlock("b", label.slice(at)));
    }),
  );
}

// The age of a loss figure. The backend says from which close its 24 hours count, from when it is
// old (a newer 4-hour candle has closed) and from when it is over; here they are only compared with
// the clock. Null where it says nothing of an age. A figure without these times is over at the end
// of its own analysis. A coin without a figure (PAXG, a stock) has an age as well: its blocks and
// its spread grow old too.
function ageStage(tile) {
  if (!tile?.age && !tile?.risk_line?.figure) return null;
  const { old, over } = lossTimes(tile);
  if (Date.now() >= over) return "over";
  return Date.now() >= old ? "old" : "fresh";
}

const lossStage = (tile) => (tile?.risk_line?.figure ? ageStage(tile) : null);

// What the board's age is read from: an answer's tile or, where the analysis was refused, the times
// of its three shares, as long as these stand on the board.
function agedTile(answer) {
  const { chances } = answer?.failed ?? {};
  const shown = chances?.board && Date.now() < Date.parse(chances.board.over_from_utc);
  return answer?.tile ?? (shown ? { age: chances.age } : undefined);
}

function lossTimes(tile) {
  return {
    old: Date.parse(tile.age?.old_from_utc ?? ""),
    over: Date.parse(lossOver(tile) ?? ""),
  };
}

const lossOver = (tile) => tile.age?.over_from_utc ?? tile.horizon_end_utc;
const lossFrom = (tile) => tile.age?.from_utc ?? tile.reference_close_utc;

function vietnamClock(utc) {
  const parts = vietnamTimeParts(utc);
  return parts ? `${parts.hour}:${parts.minute}` : "";
}

function oldWords(tile) {
  return `${BOARD_WORDS.lossOld[0]} ${vietnamClock(lossFrom(tile))}`;
}

function overWords(tile) {
  const [over, again] = BOARD_WORDS.lossOver;
  return `${over} ${vietnamMoment(lossOver(tile))}. ${again}`;
}

// Shows every figure as old, or takes it away, from the moment it is so, and looks again when the
// next one changes: one timer, and no poll. A page that was asleep is looked at when it is seen
// again. The three shares go by the same check: on the board, and in the detail that is open.
let lossTimer = null;
// The longest wait a browser's timer takes: about 24 days. The shares of 1 month last half a year.
const LONGEST_WAIT = 2 ** 31 - 1;

function checkLossAge() {
  clearTimeout(lossTimer);
  lossTimer = null;
  const times = [];
  let gone = false;
  for (const [coin, band] of board?.bands ?? []) {
    const tile = agedTile(band.cells.get("4H"));
    if (ageStage(tile) && lossStage(tile) !== band.lossStage) {
      drawLoss(coin);
      drawLine(coin);
      drawLossPart(coin);
    }
    if (ageStage(tile)) times.push(...Object.values(lossTimes(tile)));
    const shares = sharesOf(coin);
    if (shares) {
      times.push(Date.parse(shares.over_from_utc));
      if (sharesOld(coin) !== band.sharesOld) drawShares(coin);
    } else if (!band.nodes.shares.hidden) {
      drawShares(coin);
      gone = true;
    }
  }
  if (gone) {
    drawLegend();
    drawState();
  }
  if (openCell?.chances?.age) {
    times.push(Date.parse(openCell.chances.age.over_from_utc));
    drawChancesPart();
  }
  drawAged();
  const next = times.map((time) => time - Date.now()).filter((wait) => wait > 0);
  if (next.length) lossTimer = setTimeout(checkLossAge, Math.min(...next, LONGEST_WAIT));
}

document.addEventListener("visibilitychange", () => {
  if (!document.hidden) checkLossAge();
});
window.addEventListener("pageshow", checkLossAge);
// A computer that slept with the page in front fires neither of the two, and its timers may have
// stood still.
window.addEventListener("focus", checkLossAge);

// The coins for which the test finds an age, whichever it is, grouped by the close it counts from.
// The test gets the answer's times and the coin.
function ageGroups(test) {
  const groups = new Map();
  for (const [coin, { cells }] of board.bands) {
    const tile = agedTile(cells.get("4H"));
    if (!test(tile, coin)) continue;
    const from = lossFrom(tile);
    groups.set(from, [...(groups.get(from) ?? []), coin]);
  }
  return groups;
}

// In the part that stays in sight, as soon as one coin's analysis is old: from when the figures
// are, and the button for new ones. The coins are named where that does not hold for all of them
// alike. It can be so at once, when the exchange is late with its newest candle; the page then says
// it, and never analyses again by itself.
function drawAged() {
  const line = document.querySelector("#aged");
  const shut = line.hidden;
  const groups = board?.ended ? [...ageGroups(ageStage)] : [];
  const isOld = (coin) => ageStage(agedTile(board.bands.get(coin).cells.get("4H"))) !== "fresh";
  // One close, one age: the coins of a group turn old together.
  const old = groups.filter(([, coins]) => coins.some(isOld));
  line.hidden = !old.length;
  if (old.length) {
    const [all, of, since, end] = BOARD_WORDS.aged;
    const named = (coins) => (groups.length === 1 ? all : `${of} ${coins.join(", ")}`);
    const said = old
      .map(([from, coins]) => `${named(coins)} ${since} ${vietnamMoment(from)}`)
      .join(", ");
    const text = `${said[0].toUpperCase()}${said.slice(1)}, ${end}`;
    // Read out when it is written: only when it says something else.
    const place = document.querySelector("#agedSaid");
    if (place.textContent !== text) place.textContent = text;
  }
  // The part that stays in sight has another height now, and the six buttons hang under it.
  if (line.hidden !== shut) watchCells();
}

// When the results came: the end of the run and, once a cell that had failed was asked for again
// and has its answer, the time of that one too.
function resultTimes() {
  const times = [board.ended, board.retold ?? board.ended].map((time) => {
    const { hour, minute, day, month } = vietnamTimeParts(time);
    return [`${hour}:${minute}`, `${Number(day)}/${Number(month)}`];
  });
  const [[first, day], [last, lastDay]] = times;
  if (day !== lastDay) return `${first}, ${day} đến ${last}, ${lastDay}`;
  return `${first === last ? first : `${first} đến ${last}`}, ${day}`;
}

// From when the 24 hours count, for the line of state: only where that is one time for all figures.
// Its day is named where it is not the day of every result.
function fromWords() {
  const figures = ageGroups(lossStage);
  // Without any loss figure the bars have their 24 hours all the same.
  const groups = figures.size
    ? figures
    : ageGroups((tile, coin) => sharesOf(coin) && ageStage(tile));
  const [from, ...others] = groups.keys();
  if (!from || others.length) return "";
  const close = vietnamTimeParts(from);
  if (!close) return "";
  const sameDay = [board.ended, board.retold ?? board.ended]
    .map(vietnamTimeParts)
    .every(({ day, month }) => day === close.day && month === close.month);
  const day = sameDay ? "" : ` ngày ${Number(close.day)}/${Number(close.month)}`;
  return `${BOARD_WORDS.from} ${vietnamClock(from)}${day}`;
}

// Why there is no figure where the backend sent no sentence about it.
function noLossWords(answer) {
  return answer?.tile
    ? BOARD_WORDS.noLossHere
    : `Chưa có số: khung 4 giờ ${BOARD_WORDS[cellState(answer)].count}.`;
}

// The coin's own line, only for what is unusual and not said by the cells: liquidity, a system
// block. A state of the app itself is said to be none of the coin's, and that the figure above it
// is measured all the same, where there is one. Under it, why an analysis failed, in the backend's
// words.
function drawLine(coin) {
  const { cells, nodes, lossStage: stage } = board.bands.get(coin);
  const answers = singleTimeframes.map((timeframe) => [timeframe, cells.get(timeframe)]);
  const said = [];
  const complete = board.ended || answers.every(([, answer]) => answer);
  if (complete) {
    const system = (answer) => answer?.tile?.system ?? [];
    // One sentence with the timeframes it holds for, or none.
    const add = (test, words, look = "", sentence = (names) => `${words} ở ${namesOf(names)}.`) => {
      const names = answers.filter(([, answer]) => test(answer)).map(([name]) => name);
      if (names.length) said.push(textBlock("span", sentence(names), look));
      return names.length > 0;
    };
    // The timeframes are named only where it does not hold for all six.
    const [price, thin] = BOARD_WORDS.thin;
    add((answer) => answer?.tile?.lamps.liquidity === "warning", thin, "alarm", (names) => {
      const some = names.length < singleTimeframes.length ? ` ở ${namesOf(names)}` : "";
      return `${price} (${thin}${some}).`;
    });
    // Not where the data are missing altogether: that is said, and more than this.
    add(
      (answer) =>
        answer?.tile?.state &&
        answer.tile.lamps.liquidity === "unmeasured" &&
        !system(answer).some((name) => TILE_INPUT_BLOCKS.includes(name)),
      BOARD_WORDS.thinUnknown,
    );
    const [none, measured] = BOARD_WORDS.notTheCoin;
    let ofTheApp = false;
    for (const state of SYSTEM_STATES) {
      const { line, app } = BOARD_WORDS[state];
      // A cell of missing data says so itself; one with a NO_TRADE beside it does not.
      const inCell = state === "EPISTEMIC_VOID";
      const told = add(
        (answer) => (cellState(answer) === state ? !inCell : system(answer).includes(state)),
        app ? `${none} ${app}` : line,
      );
      ofTheApp ||= Boolean(app) && told;
    }
    if (ofTheApp && stage && stage !== "over") said.push(textBlock("span", measured));
    // A block that has no words here: the detail has the backend's own.
    const unknown = (answer) => system(answer).some((name) => !SYSTEM_STATES.includes(name));
    add(unknown, BOARD_WORDS.other.line, "plain");
  }
  nodes.line.replaceChildren(...said.flatMap((part, at) => (at ? [" ", part] : [part])));
  nodes.fails.replaceChildren(...(complete ? failureLines(coin) : []));
}

// The backend knows no such coin: one sentence in the place of six cells.
function drawRefusedBand(coin) {
  const { nodes, refused } = board.bands.get(coin);
  const drop = pressable("quiet drop", "Bỏ coin này", () => dropRefusedCoin(coin));
  nodes.band.classList.add("lost");
  nodes.band.replaceChildren(coinName(coin), drop, textBlock("p", refused.message, "odd"));
}

function dropRefusedCoin(coin) {
  if (chosenCoins.includes(coin)) setChosenCoins(chosenCoins.filter((name) => name !== coin));
  board.bands.get(coin).nodes.band.remove();
  board.bands.delete(coin);
  if (board.bands.size || analysisActive) {
    drawCounts();
    document.querySelector("#change").focus();
  } else {
    clearBoard();
    document.querySelector("#radarText").focus();
  }
}

// ---- What holds for the whole board

// Every cell of the coins the backend knows, whatever came for it.
function boardAnswers() {
  return [...board.bands.values()]
    .filter((band) => !band.refused)
    .flatMap((band) => singleTimeframes.map((timeframe) => band.cells.get(timeframe)));
}

function drawState() {
  const news = board.analysisMode === "NEWS_ADDON" ? "có đọc tin tức" : null;
  const bar = document.querySelector("#bar");
  const tap = document.querySelector("#tapSaid");
  const saves = document.querySelector("#savesSaid");
  bar.hidden = Boolean(board.ended);
  const from = document.querySelector("#fromSaid");
  from.textContent = board.ended ? fromWords() : "";
  from.hidden = !from.textContent;
  tap.hidden = !board.ended;
  if (!board.ended) {
    const answers = boardAnswers();
    const done = answers.filter(Boolean).length;
    bar.replaceChildren(...answers.map((_, at) => make("b", at < done ? "full" : "")));
    const running = `Đang phân tích ${board.bands.size} coin, mỗi coin sáu khung giờ`;
    sayState([running, news].filter(Boolean).join(", "));
    saves.textContent = "";
    return;
  }
  sayState([`Kết quả lúc ${resultTimes()}`, news].filter(Boolean).join(", "));
  saves.replaceChildren(...saveWords().flatMap((part) => [" · ", part]));
  tap.textContent = BOARD_WORDS.tap;
}

// This line is read out when it is written: it is written only when it says something else.
function sayState(text) {
  const line = document.querySelector("#boardSaid");
  if (line.textContent !== text) line.textContent = text;
}

// What is not saved, in words for every mix, or nothing: a cell without an analysis has nothing to
// save, and says so itself. A served reference is held for this session of the app by design: that
// is said with its coin and is no alarm. Amber is what should have been saved and was not.
function saveWords() {
  const total = boardAnswers().filter((answer) => answer?.tile).length;
  const sum = { saved: 0, session: 0, pending: 0, failed: 0, unknown: 0, not_retained: 0 };
  const held = [];
  for (const [coin, { saves }] of board.bands) {
    for (const [state, count] of Object.entries(saves ?? {})) sum[state] += count;
    if (saves?.session) held.push(`${saves.session} khung giờ ${coin}`);
  }
  const wanted = total - sum.session;
  const unsure = sum.failed + sum.unknown;
  const lost = unsure + sum.not_retained > 0 ? "poor" : "";
  const said = [
    [sum.saved && sum.saved < wanted && `đã lưu ${sum.saved}/${wanted}`, lost],
    [sum.pending && `đang lưu ${sum.pending} khung giờ`, ""],
    [unsure && `${unsure} khung giờ chưa xác nhận lưu xong, có thể không còn trong Lịch sử`, lost],
    [
      sum.not_retained && `${sum.not_retained} khung giờ không lưu, vì chưa cài nơi lưu trữ`,
      lost,
    ],
    [held.length && `Lịch sử chỉ lưu tạm kết quả của ${held.join(", ")}`, ""],
  ];
  return said.filter(([text]) => text).map(([text, look]) => textBlock("span", text, look));
}

// The verdict, counted from the answers and never before the run is over. The common sentence
// stands alone only while every analysis that could be judged is a NO_TRADE for that one reason;
// what failed is added in words. As soon as one is something else, each state is counted in its own
// words.
function drawVerdict() {
  const answers = boardAnswers();
  const total = answers.length;
  const head = document.querySelector("#strip");
  const said = document.querySelector("#stripSaid");
  const why = document.querySelector("#why");
  why.hidden = true;
  if (!board.ended) {
    head.textContent = BOARD_WORDS.running.line;
    said.textContent = `${answers.filter(Boolean).length} trong ${total} khung giờ đã xong.`;
    return;
  }
  const states = answers.map(cellState);
  const count = (state) => states.filter((one) => one === state).length;
  const traded = count("NO_TRADE");
  const unproven = answers.filter(
    (answer) => answer?.tile?.no_trade && answer.tile.skill_not_demonstrated,
  ).length;
  const notJudged = count("EPISTEMIC_VOID") + count("failed") + count("running");
  const alone = traded > 0 && unproven === traded && traded + notJudged === total;
  // An accepted claim, a permission or something unknown is no measure of risk alone.
  const [some, none] = BOARD_WORDS.verdictElse;
  head.textContent = count("other") ? some : traded ? BOARD_WORDS.verdict : none;
  why.hidden = !unproven;
  const every = [...board.bands.values()].every(({ cells }) =>
    [...cells.values()].some((answer) => cellState(answer) === "NO_TRADE"),
  );
  document.querySelector("#whyTitle").textContent =
    every && !count("other") ? BOARD_WORDS.whyTitle : BOARD_WORDS.whyTitleSome;
  const parts = [];
  if (traded) parts.push(textBlock("b", "NO_TRADE"));
  // Beside a state of an exchange or of the app itself: the answer for every coin first, then how
  // many timeframes have no result, and why. Only while every analysis that has one is a NO_TRADE
  // for that one reason; an accepted claim, or something unknown, is counted as below.
  const blocked = SYSTEM_STATES.some((state) => state !== "EPISTEMIC_VOID" && count(state));
  if (blocked && !count("other") && unproven === traded) {
    const cause = (state) => {
      const words = BOARD_WORDS[state];
      return `${count(state)} ${words.why ?? (words.app ? `do ${words.app}` : words.count)}`;
    };
    const without = [...SYSTEM_STATES, "failed", "running"].filter(count).map(cause).join(", ");
    const left = traded ? `${total - traded}` : `Cả ${total}`;
    if (traded) parts.push(`: ${BOARD_WORDS.reasonAll} `);
    said.replaceChildren(...parts, `${left} ${BOARD_WORDS.noResult} ${without}.`);
    return;
  }
  if (alone) parts.push(`: ${BOARD_WORDS.reason}`);
  else if (traded) {
    const which = ` ở ${traded === total ? `cả ${total}` : `${traded} trong ${total}`} khung giờ`;
    const [answer, because] = BOARD_WORDS.reasonSome;
    if (unproven === traded) parts.push(`${which}: ${BOARD_WORDS.reason}`);
    else parts.push(`${which}: ${answer}${unproven ? ` ${unproven} ${because}` : ""}`);
  }
  for (const state of [...SYSTEM_STATES, "other", "failed", "running"]) {
    const these = count(state);
    // Beside the common sentence the cells of missing data speak for themselves.
    if (!these || (alone && state === "EPISTEMIC_VOID")) continue;
    const which = these === total ? `Cả ${total} khung giờ` : `${these} khung giờ`;
    parts.push(`${parts.length ? " " : ""}${which} ${BOARD_WORDS[state].count}.`);
  }
  said.replaceChildren(...parts);
}

// Why analyses of a coin failed: each reason once, with the timeframes it holds for.
function failureLines(coin) {
  const { cells } = board.bands.get(coin);
  const reasons = new Map();
  for (const timeframe of singleTimeframes) {
    const answer = cells.get(timeframe);
    if (cellState(answer) !== "failed") continue;
    const { message, code } = answer.failed;
    const key = JSON.stringify([message, code]);
    if (!reasons.has(key)) reasons.set(key, { message, code, timeframes: [] });
    reasons.get(key).timeframes.push(timeframe);
  }
  return [...reasons.values()].map(({ timeframes, ...failed }) => {
    const names = namesOf(timeframes);
    const which = textBlock("b", `${names[0].toUpperCase()}${names.slice(1)}:`);
    return make("p", "", which, " ", ...failureWords(failed));
  });
}

function failureWords({ message, code }) {
  return [textBlock("span", message), code ? ` (Mã lỗi: ${code})` : ""];
}

// Six buttons for the timeframes of the coin whose detail is open. They hang under the part that
// stays in sight only while that coin's own cells have gone behind it: twice the same six is one
// too many. They lie over the page, so nothing moves when they come and go.
let cellsWatch = null;

function watchCells() {
  const cols = document.querySelector("#cols");
  cellsWatch?.disconnect();
  cellsWatch = null;
  if (!openCell || typeof IntersectionObserver !== "function") {
    cols.hidden = true;
    return;
  }
  // They stay as they are until the browser has looked: a button that is pressed keeps the focus.
  const pin = document.querySelector("#pin");
  const under = Math.round(parseFloat(getComputedStyle(pin).top) + pin.offsetHeight);
  cellsWatch = new IntersectionObserver(
    (seen) => {
      const { isIntersecting, boundingClientRect } = seen[seen.length - 1];
      cols.hidden = isIntersecting || boundingClientRect.top > under;
    },
    { rootMargin: `-${under}px 0px 0px` },
  );
  cellsWatch.observe(board.bands.get(openCell.coin).nodes.row);
}

function drawFrameButtons() {
  const six = document.querySelector("#six");
  if (!openCell) {
    six.replaceChildren();
    return;
  }
  const { coin, timeframe: shown } = openCell;
  document.querySelector("#colsSaid").textContent = `${coin}: xem khung giờ khác`;
  if (six.children.length && six.dataset.shown === `${coin} ${shown}`) {
    // The same six: a keyboard that stands on one of them stays there.
    [...six.children].forEach((step, at) => {
      step.disabled = !hasDetail(coin, singleTimeframes[at]);
    });
    return;
  }
  six.dataset.shown = `${coin} ${shown}`;
  six.replaceChildren(
    ...singleTimeframes.map((timeframe) => {
      const [number, unit] = FRAME_NAMES[timeframe].split(" ");
      const step = pressable("", number, () => {
        if (timeframe === shown) return;
        openDetail(coin, timeframe, true);
        document.querySelector("#six [aria-current]")?.focus({ preventScroll: true });
      });
      step.append(" ", textBlock("small", unit));
      step.disabled = !hasDetail(coin, timeframe);
      if (timeframe === shown) step.setAttribute("aria-current", "true");
      return step;
    }),
  );
}

// ---- A press on a cell

function hasDetail(coin, timeframe) {
  const answer = board.bands.get(coin).cells.get(timeframe);
  return Boolean(answer?.tile || answer?.failed?.missing || answer?.failed?.chances);
}

function pressCell(coin, timeframe) {
  if (!hasDetail(coin, timeframe)) {
    void askCellAgain(coin, timeframe);
    return;
  }
  if (openCell?.coin === coin && openCell.timeframe === timeframe) closeDetail();
  else openDetail(coin, timeframe);
}

// The one analysis that failed, once more. What comes of it is told as in the run (showOnBoard).
async function askCellAgain(coin, timeframe) {
  const mine = board;
  const { cells } = mine.bands.get(coin);
  const failed = cells.get(timeframe);
  if (!failed || !canAskAgain()) return;
  const asking = askOverviewAgain(coin, timeframe);
  cells.delete(timeframe);
  drawBoard();
  await asking;
  if (board !== mine) return;
  // Nothing was told: the cell is as it was.
  if (!cells.has(timeframe)) cells.set(timeframe, failed);
  drawBoard();
}

// ---- The sheet behind "Vì sao?"

function openWhy() {
  const box = document.querySelector("#whyBox");
  if (typeof box.showModal === "function") {
    box.showModal();
    return;
  }
  // A browser without <dialog>: the same sheet, laid over the page by its class.
  box.setAttribute("open", "");
  box.classList.add("laid");
  box.querySelector("button").focus();
}

function closeWhy() {
  const box = document.querySelector("#whyBox");
  if (typeof box.close === "function") {
    box.close();
    return;
  }
  box.removeAttribute("open");
  box.classList.remove("laid");
  document.querySelector("#why").focus();
}

document.querySelector("#why").addEventListener("click", openWhy);
document.querySelector("#whyForm").addEventListener("submit", (event) => {
  event.preventDefault();
  closeWhy();
});
document.querySelector("#whyBox").addEventListener("click", (event) => {
  if (event.target === event.currentTarget) closeWhy();
});

function showBoardWords() {
  for (const name of ["whyTitle", "whyReason", "whyUseTitle", "whyUse"]) {
    document.querySelector(`#${name}`).textContent = BOARD_WORDS[name];
  }
  drawLegend();
}

// Over the board what its figures leave out, under it how to read them: the red blocks, the bolt
// while there is one, the bar while there is one.
function drawLegend() {
  const tiles = (board ? boardAnswers() : []).map((answer) => answer?.tile).filter(Boolean);
  const bolts = tiles.some((tile) => tile.lamps.tail === "warning" && !tile.blocks);
  const bars = [...(board?.bands.keys() ?? [])].some(sharesOf);
  document.querySelector("#intro").textContent =
    BOARD_WORDS.intro + (bars ? ` ${BOARD_WORDS.introShares}` : "");
  const key = make("b", "key", make("i"), make("i"));
  key.setAttribute("aria-hidden", "true");
  document.querySelector("#legend").replaceChildren(
    make("p", "", key, BOARD_WORDS.legendBlocks),
    ...(bolts ? [make("p", "", bolt(), BOARD_WORDS.legendBolt)] : []),
    ...(bars ? [textBlock("p", BOARD_WORDS.legendShares)] : []),
    textBlock("p", BOARD_WORDS.legendLoss),
    textBlock("p", BOARD_WORDS.legendRadar),
    textBlock("p", BOARD_WORDS.legendOrder),
  );
}

// ---- One analysis, opened in its place: under its coin on the board, or under its row in Lịch sử

function openDetail(coin, timeframe, stay = false) {
  if (!hasDetail(coin, timeframe)) return;
  const payload = overviewPayload(coin, timeframe);
  takeDetailAway();
  const { nodes, cells } = board.bands.get(coin);
  const cell = nodes.cells.get(timeframe);
  const { tile, failed } = cells.get(timeframe);
  const detail = payload
    ? liveDetail(coin, timeframe, payload)
    : refusedDetail(coin, timeframe, failed);
  detail.classList.add(`at${singleTimeframes.indexOf(timeframe)}`);
  detail.setAttribute("role", "tabpanel");
  detail.setAttribute("aria-labelledby", cell.id);
  cell.setAttribute("aria-selected", "true");
  nodes.band.append(detail);
  openCell = { coin, timeframe, payload, detail, chances: (tile ?? failed).chances };
  drawSaveState();
  drawFrameButtons();
  checkLossAge();
  watchCells();
  if (!stay) bringBandUp(nodes.band, detail);
}

function closeDetail() {
  if (!openCell) return;
  takeDetailAway();
  drawFrameButtons();
  watchCells();
}

function takeDetailAway() {
  if (!openCell) return;
  const { coin, timeframe, detail } = openCell;
  board?.bands.get(coin)?.nodes.cells.get(timeframe).setAttribute("aria-selected", "false");
  detail.remove();
  openCell = null;
}

// The band comes up under the part that stays in sight, so that its cells and the detail are seen
// together. On a computer nothing moves while the detail is seen whole.
function bringBandUp(band, detail) {
  if (typeof band.getBoundingClientRect !== "function") return;
  const header = document.querySelector(".marquee").getBoundingClientRect().bottom;
  const under = header + document.querySelector("#pin").getBoundingClientRect().height;
  const whole = detail.getBoundingClientRect().bottom <= window.innerHeight;
  if (whole && !onPhone()) return;
  window.scrollBy({ top: band.getBoundingClientRect().top - under, behavior: scrollStyle() });
}

function detailFrame(title, line, close, parts, folds) {
  const heading = textBlock("h3", title);
  heading.setAttribute("data-keep-text", "");
  heading.setAttribute("tabindex", "-1");
  const head = make("div", "", heading, line ? textBlock("p", line) : null);
  return make(
    "section",
    "detail",
    make("header", "", head, pressable("quiet", "Đóng", close)),
    make("div", "parts", ...parts),
    ...folds,
  );
}

function candleLine(timeframe, close) {
  const when = vietnamMoment(close);
  return `Khung ${timeframe}${when ? `, nến đóng lúc ${when} (giờ Việt Nam)` : ""}`;
}

function detailPart(title, ...content) {
  return make("section", "", textBlock("h4", title), ...content);
}

function pairList(rows) {
  return make(
    "dl",
    "pairs",
    ...rows.flatMap(([label, value]) => [
      textBlock("dt", label),
      value instanceof Object ? value : textBlock("dd", value),
    ]),
  );
}

// A closed part of a detail. What is in it is built when it is first opened: opening a detail asks
// the backend for nothing, and the technical part (its live calibration figures) does.
function detailFold(title, build) {
  const fold = make("details", "", textBlock("summary", title));
  let built = false;
  fold.addEventListener("toggle", () => {
    if (built || !fold.open) return;
    built = true;
    fold.append(make("div", "fold", ...build()));
  });
  return fold;
}

function closeDetailOf(coin, timeframe) {
  const cell = board.bands.get(coin).nodes.cells.get(timeframe);
  closeDetail();
  cell.focus();
}

// There is no analysis, and why is said: the exchange has too few candles in this timeframe or, in
// the backend's words, what failed, with a button to ask for this one again. Under it the three
// shares that the backend gives all the same.
function refusedDetail(coin, timeframe, failed) {
  const why = reasonItem("Sàn chưa có đủ nến ở khung giờ này để phân tích.", {
    block: "EPISTEMIC_VOID",
  });
  const again = pressable("quiet retry", "Thử lại", () => {
    closeDetailOf(coin, timeframe);
    void askCellAgain(coin, timeframe);
  });
  again.disabled = !canAskAgain();
  const reason = failed.missing
    ? [
        textBlock("strong", "Data cannot support an assessment", "stamp"),
        make("ul", "why-list", why),
        textBlock("p", "Đây là thiếu dữ liệu, không phải nhận định về thị trường.", "aside"),
      ]
    : [make("p", "", ...failureWords(failed)), again];
  return detailFrame(
    `${coin} · ${FRAME_NAMES[timeframe]}`,
    candleLine(timeframe, null),
    () => closeDetailOf(coin, timeframe),
    [
      detailPart("Kết quả kiểm tra", ...reason),
      chancesPart(failed.chances),
      lossPart(coin, timeframe, null),
    ].filter(Boolean),
    [],
  );
}

// An analysis of the board, from the payload the page already holds.
function liveDetail(coin, timeframe, payload) {
  const screen = payload.first_screen ? firstScreenOf(payload) : null;
  const view = decisionViewOf(payload);
  const checks = Object.keys(payload.decision_synthesis ?? {}).length > 0;
  return detailFrame(
    `${coin} · ${FRAME_NAMES[timeframe]}`,
    candleLine(timeframe, view?.time?.reference_close_utc),
    () => closeDetailOf(coin, timeframe),
    [
      resultPart(payload, view, screen?.no_trade),
      chancesPart(chancesOf(payload.chances)),
      lossPart(coin, timeframe, payload),
      dataPart(payload, view, screen?.data),
    ].filter(Boolean),
    [
      detailFold("Thông tin khác (kỹ thuật)", () =>
        technicalSections(payload, payload.detail_view, {
          result: !screen?.no_trade,
          rest: checks,
        }),
      ),
    ],
  );
}

// A reason's sign: its lamp where it is a measured finding, the eye for the missing evidence, "?"
// for data that are missing, "!" for a system block. The sentence beside it says it in words.
const REASON_SIGNS = {
  LIQUIDITY_NOT_VIABLE: "\uE001",
  TAIL_RISK_BREACH: "\uE002",
  EXECUTION_COST_TOO_HIGH: "\uE003",
};

function reasonItem(text, block) {
  const missing = ["EPISTEMIC_VOID", "LIQUIDITY_NOT_VIABLE"].includes(block?.block);
  const [sign, className] =
    block?.kind === "RISK"
      ? [REASON_SIGNS[block.block] ?? "!", "mark on"]
      : block?.kind === "EVIDENCE"
        ? ["\uE004", "mark"]
        : [missing ? "?" : "!", "mark miss"];
  const mark = textBlock("b", block ? sign : "·", block ? className : "mark");
  mark.setAttribute("aria-hidden", "true");
  return make("li", "", mark, textBlock("span", text));
}

// The backend lists the reasons of a NO_TRADE by kind, the risk reasons last (first_screen.py).
const REASON_KINDS = ["SYSTEM_OR_DATA", "EVIDENCE", "RISK"];

// The result with every reason, in the backend's words and order. Without a NO_TRADE it is the
// view's own headline and sentence, and each gate that is active. The backend's sentence about the
// worst falls stands right under the reasons: it is what a red cell is pressed for.
function resultPart(payload, view, trade) {
  const gates = gateViewOf(payload);
  const blocks = Array.isArray(gates?.blocks) ? gates.blocks : [];
  const { fallsLine } = boardDisplayOf(payload);
  const falls = fallsLine ? textBlock("p", fallsLine) : null;
  if (trade) {
    const kinds = [...blocks].sort(
      (one, other) => REASON_KINDS.indexOf(one.kind) - REASON_KINDS.indexOf(other.kind),
    );
    const known = kinds.length === trade.reason_lines.length;
    return detailPart(
      "Kết quả kiểm tra",
      textBlock("strong", trade.headline, "stamp"),
      make(
        "ul",
        "why-list",
        ...trade.reason_lines.map((line, at) => reasonItem(line, known ? kinds[at] : null)),
      ),
      falls,
      textBlock("p", trade.framing, "aside"),
    );
  }
  // Without that head the gates' own word stands here, under the label it never goes without.
  const { disposition } = payload.frontend_display ?? {};
  const word =
    disposition === GATE_WORD ? pairList([[dispositionLabel(view), disposition]]) : null;
  if (!view) {
    return detailPart(
      "Kết quả kiểm tra",
      textBlock("p", "Detail Analysis is unavailable for this result."),
      word,
    );
  }
  // A NO_TRADE whose reasons cannot be read is said all the same.
  const headline = backendText(payload.first_screen?.no_trade?.headline);
  const reasons = blocks
    .filter((block) => backendText(block?.headline) && backendText(block?.detail))
    .map((block) => reasonItem(`${block.headline}: ${block.detail}`, block));
  return detailPart(
    "Kết quả kiểm tra",
    ...(headline ? [textBlock("strong", headline, "stamp")] : []),
    textBlock("strong", view.headline, "stamp"),
    textBlock("p", view.detail),
    headline ? null : word,
    ...(reasons.length ? [make("ul", "why-list", ...reasons)] : []),
    falls,
    ...gateFramingBlocks(gates),
  );
}

// The three shares, open in every timeframe, in the backend's sentences and their order. Once their
// time is over they stay, small and pale, under the title that says so.
function chancesPart(block) {
  if (!block) return null;
  const { source, tiles } = block;
  const over = chancesOver(block);
  const line = textBlock("p", source.line, source.before_tiles ? "borrowed" : "");
  const part = detailPart(
    over ? block.title_over : block.title,
    over ? textBlock("p", block.span_line_over, "borrowed") : textBlock("p", block.span_line),
    backendText(block.join_line) ? textBlock("p", block.join_line) : null,
    ...block.notices.map((notice) => textBlock("p", notice, "borrowed")),
    source.before_tiles ? line : null,
    make("dl", "trio", ...tiles.map(shareTile)),
    over ? pressable("quiet again-here", "Phân tích lại", analyseAgain) : null,
    textBlock("p", block.half_line),
    backendText(block.still_line) ? textBlock("p", block.still_line) : null,
    source.before_tiles ? null : line,
    textBlock("p", block.closing_line, "aside"),
  );
  part.classList.add("chances");
  part.classList.toggle("lent", over || source.before_tiles === true);
  part.classList.toggle("gone", over);
  return part;
}

const chancesOver = ({ age }) => Boolean(age) && Date.now() >= Date.parse(age.over_from_utc);

// "Khả năng", and what of on a line of its own: a bare "Lên 47%" was read as a rise of 47%.
function shareTile({ label, figure }) {
  const words = label.trim().split(/\s+/);
  const [first, rest] = [words.slice(0, 2).join(" "), words.slice(2).join(" ")];
  const said = rest ? [`${first} `, make("br"), rest] : [first];
  return make("div", "", make("dt", "", ...said), textBlock("dd", figure));
}

// The shares of the open detail, drawn once more when their time is over; then with the button that
// reads as the board's own does.
function drawChancesPart() {
  const { chances, detail } = openCell;
  if (!chancesOver(chances)) return;
  const part = detail.querySelector(".chances");
  if (!part.classList.contains("gone")) part.replaceWith(chancesPart(chances));
  updateAgainButton();
}

// The 24-hour loss line, whole and under its own title, as the backend sends it. It belongs to the
// 4-hour analysis: the others lead there, and do not repeat the figure.
function lossPart(coin, timeframe, payload) {
  const own = timeframe === "4H" ? payload : overviewPayload(coin, "4H");
  const risk = own?.risk_line;
  const display = risk?.display;
  const [elsewhere, where, go] = BOARD_WORDS.lossElsewhere;
  const part = (...content) => {
    const section = detailPart(...content);
    section.classList.add("loss-part");
    return section;
  };
  const tile = own ? tileOf(own) : null;
  const known = tile?.risk_line ?? null;
  const stage = lossStage(tile);
  if (!known) {
    const answer = board?.bands.get(coin)?.cells.get("4H");
    return part(elsewhere, textBlock("p", noLossWords(answer)));
  }
  // Of an old figure nothing here says "24 giờ tới", its title least of all.
  const title = stage === null || stage === "fresh" ? null : oldWords(tile);
  if (stage === "over") return part(title, textBlock("p", BOARD_WORDS.lossGone));
  if (timeframe !== "4H" && known.figure) {
    const there = pressable("quiet", go, () => {
      openDetail(coin, "4H");
      openCell.detail.querySelector("h3").focus({ preventScroll: true });
    });
    return part(title ?? elsewhere, title ? null : textBlock("p", where), there);
  }
  const quiet = [display.caveat_line, display.honesty_line].filter((line) => backendText(line));
  const { exampleLine, noteLine } = known.figure ? boardDisplayOf(own) : {};
  const whole = part(
    title ?? backendText(display.title) ?? elsewhere,
    ...(known.figure ? [textBlock("b", `Hơn ${known.figure}`, "figure")] : []),
    textBlock("p", display.line),
    known.figure ? textBlock("p", BOARD_WORDS.lossRadar) : null,
    exampleLine ? textBlock("p", exampleLine, "example") : null,
    noteLine ? textBlock("p", noteLine) : null,
    ...quiet.map((line) => textBlock("p", line, "aside")),
    ...(known.validation_line ? [textBlock("p", known.validation_line, "seal")] : []),
  );
  whole.classList.toggle("old", stage === "old");
  return whole;
}

// The 4-hour answer came while another timeframe of the same coin was open.
function drawLossPart(coin) {
  if (openCell?.coin !== coin) return;
  const { timeframe, payload, detail } = openCell;
  detail.querySelector(".loss-part").replaceWith(lossPart(coin, timeframe, payload));
}

function percentOf(value) {
  return typeof value === "number" && Number.isFinite(value)
    ? formatPct(value * 100).replace(".", ",")
    : "chưa đo được";
}

function moneyOf(value) {
  return typeof value === "number" && Number.isFinite(value)
    ? `${String(Math.round(value)).replace(/\B(?=(\d{3})+$)/g, ".")} USDT`
    : "chưa đo được";
}

// What was measured, and what was not. No word here is green: the state of the data was read as if
// it spoke of the coin.
function dataPart(payload, view, data) {
  const book = payload.liquidity_state?.status === "OK" ? payload.liquidity_state : {};
  const save = make("dd");
  save.setAttribute("data-save-receipt", "");
  const saveNote = make("p", "aside");
  saveNote.setAttribute("data-save-note", "");
  const rows = [
    [BOARD_WORDS.spread, percentOf(book.spread_frac)],
    [BOARD_WORDS.depth, moneyOf(book.top_depth_quote)],
    [BOARD_WORDS.cost, percentOf(view?.cost?.round_trip_cost_frac)],
    ["Lưu kết quả", save],
  ];
  const caveat = backendText(view?.cost?.caveat);
  const state = data?.tone === "ok"
    ? textBlock("b", BOARD_WORDS.qualityGood)
    : textBlock("b", `${BOARD_WORDS.quality} ${data?.word}`, "poor");
  const quality = data
    ? make("p", "", state, ` ${data.text}`)
    : backendText(view?.data?.summary)
      ? textBlock("p", view.data.summary)
      : null;
  return detailPart(
    BOARD_WORDS.data,
    pairList(rows),
    saveNote,
    caveat ? textBlock("p", caveat, "aside") : null,
    quality,
  );
}

// The save state of the analysis that is open, as the one walk over the saves knows it now.
function drawSaveState() {
  if (!openCell?.payload) return;
  const { payload, detail } = openCell;
  const state = overviewSaves.stateOf(payload.run_id);
  const text = saveStateText(state, payload);
  const held = ["SAVED", "SESSION"].includes(state) && referenceHistoryLine(payload) !== null;
  const short = held
    ? BOARD_WORDS.saveSession
    : text === SAVE_RECEIPT_TEXT.FAILED
      ? BOARD_WORDS.saveUnsure
      : null;
  detail.querySelector("[data-save-receipt]").textContent = short ?? text;
  const note = detail.querySelector("[data-save-note]");
  note.textContent = short ? text : "";
  note.hidden = !short;
}

// ---- The followed coins

function readLocalWatchlist() {
  try {
    const parsed = JSON.parse(localStorage.getItem(watchlistStorageKey) || "[]");
    return Array.isArray(parsed) ? parsed.filter((item) => typeof item === "string") : [];
  } catch {
    return [];
  }
}

function writeLocalWatchlist(symbols) {
  localStorage.setItem(watchlistStorageKey, JSON.stringify([...new Set(symbols)].slice(0, 20)));
}

// The watchlist's own line. It never writes the header badge: an answer's storage status reaches
// the badge where the answer is read (updateStatusFromPayload), once. Written from here as well,
// the badge took a made-up UNAVAILABLE from a load or change that reported nothing, and an older
// answer's status over a newer one when the list was drawn again with its history.
// `status` is null when a load or change brought no storage status back (a load that failed, or
// an answer that names none); the line then reads as it always did for a list drawn from the
// browser: UNAVAILABLE. The line's tooltip is an earlier failed load's error: it goes when the
// line is written again (a failed load sets its own after this).
function setWatchlistStatus(status) {
  const target = document.querySelector("#watchlistStatus");
  target.title = "";
  const shown = status ?? "UNAVAILABLE";
  const browserFallback = status !== "OK";
  target.textContent = browserFallback
    ? `Watchlist persistence: ${shown}. Browser fallback is active.`
    : "Watchlist persistence: OK";
}

function watchlistFailureMessage(status, payload) {
  if (status === 400) {
    // The backend says what is wrong: a name it does not know, or a full list.
    const message = payload?.detail?.error?.message;
    if (typeof message === "string" && message.trim()) return message.trim();
  }
  if (status === 401) {
    return "Your session is not authorized. Sign in and try the watchlist change again.";
  }
  if (status === 422) {
    return "The watchlist change was not accepted. Check the entry and try again.";
  }
  if (status === 429) {
    return "Too many watchlist changes were requested. Wait a moment and try again.";
  }
  if (typeof status !== "number") {
    return "Unable to reach the service. Check your connection and try again.";
  }
  return "The watchlist change could not be saved. Try again shortly.";
}

// A watchlist change the backend refused or that never reached it (a rejected symbol, a rate
// limit, a network error). Such an answer carries no storage status, so the header badge is left
// as it was: storage was not asked. An accepted change carries one (renderWatchlist shows it).
function renderWatchlistMutationFailure(status, payload) {
  const target = document.querySelector("#watchlistStatus");
  const message = watchlistFailureMessage(status, payload);
  target.textContent = `Watchlist persistence: WRITE FAILED. ${message}`;
  target.title = "";
}

function latestRunsByNormalizedSymbol(runs) {
  const latestBySymbol = new Map();
  for (const run of runs) {
    if (
      typeof run.normalized_symbol === "string" &&
      !latestBySymbol.has(run.normalized_symbol)
    ) {
      latestBySymbol.set(run.normalized_symbol, run);
    }
  }
  return latestBySymbol;
}

function watchRow(symbol, latest, known) {
  const coin = coinOf(symbol);
  const analyse = pressable("quiet", "Phân tích 6 khung", () => {
    if (analysisActive) return;
    showTab("board");
    void startOverview([coin], document.querySelector("#news").value);
  });
  analyse.setAttribute("aria-label", `Phân tích ${coin}, cả 6 khung giờ`);
  analyse.setAttribute("data-analyses", "");
  analyse.disabled = analysisActive;
  const remove = pressable("quiet", "Remove", () => removeWatchlistSymbol(symbol));
  remove.setAttribute("aria-label", `Bỏ ${coin} khỏi danh sách`);
  const row = make("li", "", coinName(coin), make("div", "acts", analyse, remove));
  if (!known) return row;
  if (!latest) {
    row.append(textBlock("p", "No recent analysis found.", "when"));
    return row;
  }
  const timeframe = FRAME_NAMES[latest.primary_timeframe] ?? latest.primary_timeframe;
  const when = [
    `Phân tích gần nhất: ${vietnamMoment(latest.as_of_utc) ?? "không rõ giờ"}`,
    timeframe && `khung ${timeframe}`,
  ];
  row.append(textBlock("p", when.filter(Boolean).join(" · "), "when"));
  return row;
}

function setFollowedCoins(symbols) {
  followedCoins = [...new Set(symbols.map(coinOf))];
  drawOffers();
}

function renderWatchlist(symbols, status, runs = null) {
  const target = document.querySelector("#watchlistList");
  setWatchlistStatus(status);
  setFollowedCoins(symbols);
  if (!symbols.length) {
    target.replaceChildren(make("li", "", textBlock("p", "No symbols yet.", "when")));
    return;
  }
  const latest = Array.isArray(runs) ? latestRunsByNormalizedSymbol(runs) : null;
  target.replaceChildren(
    ...symbols.map((symbol) => watchRow(symbol, latest?.get(symbol), Boolean(latest))),
  );
}

// The followed coins, for the chips under the button: the list alone, once a session begins.
async function loadFollowedCoins() {
  const generation = sessionGeneration;
  let symbols = [];
  try {
    const payload = await sessionApi("/v1/watchlist");
    const local = payload.persistence_status === "OK" ? [] : readLocalWatchlist();
    symbols = local.length ? local : payload.symbols || [];
  } catch {
    symbols = readLocalWatchlist();
  }
  if (generation === sessionGeneration) setFollowedCoins(symbols);
}

async function loadWatchlist() {
  const historyRequest = sessionApi("/v1/runs")
    .then((payload) => (Array.isArray(payload.runs) ? payload.runs : []))
    .catch(() => null);
  try {
    const payload = await sessionApi("/v1/watchlist");
    let symbols = payload.symbols || [];
    if (payload.persistence_status !== "OK") {
      const localSymbols = readLocalWatchlist();
      symbols = localSymbols.length ? localSymbols : symbols;
      writeLocalWatchlist(symbols);
    }
    // An answer that names no storage status reports none (null).
    const status = namedStorageStatus(payload.persistence_status);
    renderWatchlist(symbols, status);
    const runs = await historyRequest;
    if (runs !== null) {
      renderWatchlist(symbols, status, runs);
    }
  } catch (error) {
    // The load failed (a network error, a refusal, a server error): no storage status came back.
    renderWatchlist(readLocalWatchlist(), null);
    document.querySelector("#watchlistStatus").title = error.message || "Watchlist unavailable";
  }
}

async function addWatchlistSymbol(symbol) {
  try {
    const payload = await sessionApi("/v1/watchlist", {
      method: "POST",
      body: JSON.stringify({ symbol }),
    });
    const envelope =
      payload && typeof payload === "object" && !Array.isArray(payload) ? payload : {};
    let symbols = Array.isArray(envelope.symbols)
      ? envelope.symbols.filter((item) => typeof item === "string")
      : [];
    // An answer that names no storage status reports none (null).
    const persistenceStatus = namedStorageStatus(envelope.persistence_status);
    if (persistenceStatus !== "OK") {
      symbols = [...new Set([...readLocalWatchlist(), ...symbols])].slice(0, 20);
      writeLocalWatchlist(symbols);
    }
    renderWatchlist(symbols, persistenceStatus);
  } catch (error) {
    const failure = error && typeof error === "object" && !Array.isArray(error) ? error : null;
    renderWatchlistMutationFailure(failure?.status, failure?.payload);
  }
}

async function removeWatchlistSymbol(symbol) {
  try {
    const payload = await sessionApi(`/v1/watchlist/${encodeURIComponent(symbol)}`, {
      method: "DELETE",
    });
    const envelope =
      payload && typeof payload === "object" && !Array.isArray(payload) ? payload : {};
    let symbols = Array.isArray(envelope.symbols)
      ? envelope.symbols.filter((item) => typeof item === "string")
      : [];
    // An answer that names no storage status reports none (null).
    const persistenceStatus = namedStorageStatus(envelope.persistence_status);
    if (persistenceStatus !== "OK") {
      symbols = readLocalWatchlist().filter((item) => item !== symbol);
      writeLocalWatchlist(symbols);
    }
    renderWatchlist(symbols, persistenceStatus);
  } catch (error) {
    const failure = error && typeof error === "object" && !Array.isArray(error) ? error : null;
    renderWatchlistMutationFailure(failure?.status, failure?.payload);
  }
}

document.querySelector("#watchlistForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const symbol = String(new FormData(event.currentTarget).get("symbol") || "").trim();
  if (!symbol) {
    return;
  }
  await addWatchlistSymbol(symbol);
});

async function handleDevFormSubmit(event) {
  event.preventDefault();
  const code = new FormData(event.currentTarget).get("code");
  try {
    await api("/v1/auth/dev", {
      method: "POST",
      body: JSON.stringify({ code }),
    });
    document.querySelector("#devResult").textContent = "Dev Mode ready.";
  } catch (error) {
    document.querySelector("#devResult").textContent = loginFailureMessage(
      error?.status,
      error?.payload,
    );
  }
}

function devToolFailureMessage(action, status, payload) {
  const failure = loginFailureMessage(status, payload);
  if (status === 401) {
    return `${action} failed: Dev Mode re-auth is needed; your normal session remains active. ${failure}`;
  }
  return `${action} failed: ${failure}`;
}

async function exportDebugRun(run, target) {
  try {
    // A run's export carries the run's own storage status, from when the run was made.
    const exported = await api(`/v1/debug/export/${run.run_id}`, {}, { storedRecord: true });
    target.textContent = JSON.stringify(exported, null, 2);
  } catch (error) {
    target.textContent = devToolFailureMessage(
      `Exporting run ${run.run_id}`,
      error?.status,
      error?.payload,
    );
  }
}

async function loadDebugRuns() {
  const target = document.querySelector("#devResult");
  try {
    const runs = await api("/v1/debug/runs");
    target.textContent = JSON.stringify(runs, null, 2);
    for (const run of runs.runs) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "quiet";
      button.textContent = `Export ${run.run_id}`;
      button.addEventListener("click", async () => {
        await exportDebugRun(run, target);
      });
      target.append(document.createElement("br"), button);
    }
  } catch (error) {
    target.textContent = devToolFailureMessage(
      "Loading the run list",
      error?.status,
      error?.payload,
    );
  }
}

document.querySelector("#devForm").addEventListener("submit", handleDevFormSubmit);
document.querySelector("#loadRuns").addEventListener("click", loadDebugRuns);

// DECOR-BEGIN
// Trang trí: đêm giao thừa ở một thành phố neon, vẽ bằng điểm ảnh to như máy game. Mặt trời là đồng xu
// lỗ vuông mọc sau mái nhà; hai bên là câu đối neon, trên mái có hoa mai. Xu và bao lì xì chỉ rơi ở màn
// hình vào app; khi đang xem kết quả thì khung cảnh đứng yên. Không đọc dữ liệu của app và không bao giờ
// phản ứng với kết quả của coin nào.
// `place.sign`, `place.door`: hai khối ở màn hình vào app, để đồng xu không nằm dưới chữ.
// `place.glass`: một canvas trong thanh trên cùng, vẽ một dải thành phố đứng yên.
function createDecor(canvas, place = {}) {
  const ctx = canvas && canvas.getContext ? canvas.getContext("2d", { alpha: false }) : null;
  if (!ctx) return { setMode() {}, setOn() {}, burst() {} };

  const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
  const between = (a, b) => a + Math.random() * (b - a);
  let S = 3, W = 1, H = 1, ground = 1; // one drawn pixel in CSS pixels; the scene in drawn pixels
  let sun = { x: 0, y: 0, R: 1, half: 1 }, kept = []; // the great coin; places that nothing may fall into
  let mode = "login", on = true, raf = 0, last = 0, clock = 0;
  let base = null, windows = [], masts = [], signs = [], cat = null, train = null, cars = [];
  let falling = [], front = null, thrown = [];

  // The same city on every visit: a small generator of its own, never the app's.
  let seed = 1;
  const next = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const pick = (list) => list[Math.floor(next() * list.length)];

  function sheet(w, h, draw) {
    const made = document.createElement("canvas");
    made.width = Math.max(1, Math.round(w));
    made.height = Math.max(1, Math.round(h));
    const g = made.getContext("2d");
    g.imageSmoothingEnabled = false;
    draw(g, made.width, made.height);
    return made;
  }

  // Pictures as rows of letters, one letter for one colour.
  function sprite(rows, colours) {
    return sheet(rows[0].length, rows.length, (g) => {
      rows.forEach((row, y) => [...row].forEach((name, x) => {
        if (!colours[name]) return;
        g.fillStyle = colours[name];
        g.fillRect(x, y, 1, 1);
      }));
    });
  }

  const COIN = sprite([
    "....oooo....", "..oohhhhoo..", ".ohhyyyyydo.", ".ohyyyyyydo.", "ohyyooooyydo", "ohyyo..oyydo",
    "ohyyo..oyydo", "ohyyooooyydo", ".ohyyyyyydo.", ".odyyyyyddo.", "..ooddddoo..", "....oooo....",
  ], { o: "#7a2b00", h: "#fff6b0", y: "#ffd21a", d: "#e98a00" });
  const COIN_EDGE = sprite([
    ".oo.", "ohdo", "ohdo", "ohdo", "ohdo", "ohdo", "ohdo", "ohdo", "ohdo", "ohdo", "ohdo", ".oo.",
  ], { o: "#7a2b00", h: "#fff6b0", d: "#e98a00" });
  const LIXI = sprite([
    "ddddddddd", "drrrrrrrd", "drrrrrrrd", "ddrrrrrdd", "drdrrrdrd", "drrdydrrd", "drryyyrrd",
    "drrryrrrd", "drrrrrrrd", "drrrrrrrd", "drrrrrrrd", "ddddddddd",
  ], { d: "#8e0a26", r: "#ff2f4f", y: "#ffe11a" });
  const LIXI_TURNED = sprite([
    "ddddd", "drrrd", "drrrd", "drrrd", "dryrd", "dryrd", "drrrd", "drrrd", "drrrd", "ddddd",
  ], { d: "#8e0a26", r: "#d81f3f", y: "#ffe11a" });
  const MAI = sprite([".yy..", "yyyyy", "yyryy", ".yyyy", ".y.y."], { y: "#ffd21a", r: "#ff2f4f" });
  const BUD = sprite([".y.", "yry", ".y."], { y: "#ffe96a", r: "#ff9a2a" });
  // The lucky cat as a neon sign: one tube, two positions of its paw.
  const CAT = [
    "....y..........y........", "...yyy........yyy.......", "...y.yy......yy.y.......",
    "...y..yyyyyyyy..y.......", "..y..............y......", "..y..............y......",
    ".y....y......y....y.....", ".y...y.y....y.y...y.....", ".y................y.....",
    ".y.......rr.......y.....", ".y....y..yy..y....y.....", "..y....yy..yy....y......",
    "...y............y.......", "...rrrrrrrrrrrrrr.......", "..y......cc......y......",
    "..y.....c..c.....y......", ".y......c..c......y.....", ".y.......cc.......y.....",
    ".y................y.....", ".y...y........y...y.....", ".y...y........y...y.....",
    "..yyyyyyyyyyyyyyyy......",
  ];
  const PAW_UP = [
    "....................yy..", "...................y..y.", "...................y..y.",
    "...................y..y.", "...................y..y.", "...................y..y.",
    "...................y..y.", "...................y..y.", "...................y..y.",
    "...................y..y.", "...................y..y.", "..................y...y.",
    "..................y..y..", ".................y...y..", "..................y.y...",
    "...................y....",
  ];
  const PAW_DOWN = [
    "........................", "........................", "........................",
    "........................", "........................", "....................yy..",
    "...................y..y.", "...................y..y.", "...................y..y.",
    "...................y..y.", "...................y..y.", "..................y...y.",
    "..................y..y..", ".................y...y..", "..................y.y...",
    "...................y....",
  ];

  // Ordered dithering, four by four: how old machines made many colours out of few.
  const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
  function dithered(stops, t, x, y) {
    let at = 0;
    while (at < stops.length - 2 && t > stops[at + 1][0]) at += 1;
    const [from, low] = stops[at], [to, high] = stops[at + 1];
    const part = Math.min(1, Math.max(0, (t - from) / (to - from)));
    return part * 16 > BAYER[(y & 3) * 4 + (x & 3)] + 0.5 ? high : low;
  }
  const SKY = [
    [0, [9, 4, 14]], [0.3, [17, 7, 25]], [0.5, [38, 10, 36]], [0.66, [78, 13, 44]],
    [0.8, [142, 21, 50]], [0.91, [220, 44, 56]], [1, [255, 112, 48]],
  ];
  const SUN = [[0, [255, 250, 190]], [0.35, [255, 225, 26]], [0.7, [255, 158, 20]], [1, [255, 82, 48]]];

  // Where the great coin stands: it rises from behind the roofs, and ends under the words above it.
  function setSun() {
    const box = (part) => {
      const at = mode === "login" && place[part]?.getBoundingClientRect();
      return at && at.height ? { left: at.left / S, right: at.right / S, top: at.top / S, bottom: at.bottom / S } : null;
    };
    const sign = box("sign"), door = box("door"), wide = W > 260;
    ground = Math.round(H * (mode === "login" ? (wide ? 0.82 : 0.63) : 0.86));
    if (mode === "login" && !wide && door) ground = Math.round(door.top) - 2;
    let R = wide ? H * 0.3 : W * 0.37;
    if (sign) R = Math.min(R, (ground - sign.bottom - 4) / 2);
    R = Math.max(18, Math.round(R));
    sun = { x: Math.round(W / 2), y: Math.round(ground - R * (mode === "login" ? 1 : 0.8)), R, half: Math.round(R * 0.24) };
    kept = sign ? [[sign.left - 3, sign.top - 2, sign.right + 3, sign.bottom + 2]] : [];
  }

  function paintSky(g) {
    const picture = g.createImageData(W, ground);
    const { x: cx, y: cy, R, half } = sun;
    for (let y = 0; y < ground; y += 1) {
      for (let x = 0; x < W; x += 1) {
        let colour = dithered(SKY, y / ground, x, y);
        const dx = x - cx, dy = y - cy, far = Math.hypot(dx, dy);
        if (far < R) {
          const hole = Math.max(Math.abs(dx + 0.5), Math.abs(dy + 0.5));
          // The lower half is cut into bars that grow, as on the covers of old games.
          const cut = dy > R * 0.3 && (dy - R * 0.3) % 9 < 1 + (dy / R) * 4.2;
          if (hole > half && !cut) colour = dithered(SUN, (dy + R) / (2 * R), x, y);
          if (hole > half && hole <= half + 2 && !cut) colour = [176, 60, 20];
          if (far > R - 5 && far < R - 3 && !cut) colour = [224, 110, 20];
        } else if (far < R + 16 && (R + 16 - far) > BAYER[(y & 3) * 4 + (x & 3)]) {
          colour = colour.map((part, at) => Math.min(255, part + [46, 14, 6][at]));
        }
        const at = (y * W + x) * 4;
        picture.data[at] = colour[0];
        picture.data[at + 1] = colour[1];
        picture.data[at + 2] = colour[2];
        picture.data[at + 3] = 255;
      }
    }
    g.putImageData(picture, 0, 0);
    for (let i = 0; i < (W * ground) / 900; i += 1) {
      const x = Math.floor(next() * W), y = Math.floor(next() * ground * 0.4);
      g.fillStyle = pick(["#6d3a63", "#b98aa8", "#fff6ea"]);
      if (Math.hypot(x - cx, y - cy) > R + 2) g.fillRect(x, y, 1, 1);
    }
  }

  // No roof may stand before the opening of the coin; on a phone, where the coin is small, before none of it
  // above the lower edge of the opening.
  function clear(x, w, top) {
    const { x: cx, y: cy, R, half } = sun, side = W > 260 ? half + 4 : R;
    return x + w > cx - side && x < cx + side ? Math.max(top, cy + half + 5 + ((x * 7) % 8)) : top;
  }

  // Two uneven sprays of mai, the yellow blossom of a southern Tet, on the roofs in front.
  function spray(g, x, y, side, steps) {
    g.fillStyle = "#3b1322";
    const knots = [[0, 0]];
    steps.forEach(([dx, dy]) => {
      const [fx, fy] = knots.at(-1);
      const long = Math.max(Math.abs(dx), Math.abs(dy));
      for (let at = 0; at <= long; at += 1) {
        g.fillRect(x + side * Math.round(fx + (dx * at) / long), y + Math.round(fy + (dy * at) / long), 2, 1);
      }
      knots.push([fx + dx, fy + dy]);
    });
    knots.slice(1).forEach(([kx, ky], at) => {
      const flower = at % 3 === 2 ? BUD : MAI;
      g.drawImage(flower, Math.round(x + side * kx - flower.width / 2), Math.round(y + ky - 3));
      if (at % 2 === 0) g.drawImage(BUD, Math.round(x + side * (kx - 5) - 1), Math.round(y + ky + 2));
      else g.drawImage(MAI, Math.round(x + side * (kx + 4) - 2), Math.round(y + ky - 6));
    });
  }

  function tower(g, x, top, w, colour, lit, chance) {
    g.fillStyle = colour;
    g.fillRect(x, top, w, ground - top);
    for (let wy = top + 4; wy < ground - 6; wy += 4) {
      for (let wx = x + 2; wx < x + w - 2; wx += 3) {
        if (next() > chance) continue;
        const tone = pick(lit);
        g.fillStyle = tone;
        g.fillRect(wx, wy, next() > 0.7 ? 2 : 1, 2);
        windows.push([wx, wy, tone, colour]);
      }
    }
  }

  function paintCity(g) {
    const tall = Math.min(ground, 230);
    for (let x = -6; x < W;) {
      const w = 7 + Math.floor(next() * 9);
      tower(g, x, clear(x, w, Math.round(ground - tall * (0.1 + next() * 0.2))), w, "#3d1030", ["#7e2748", "#a5383f"], 0.24);
      x += w;
    }
    // Two shapes that anyone from Saigon knows, without a name. On a phone they step aside for the coin.
    const lotus = Math.round(W * (W > 260 ? 0.24 : 0.04)), needle = Math.round(W * (W > 260 ? 0.76 : 0.97));
    g.fillStyle = "#2b0b29";
    for (let y = 0; y < tall * 0.5; y += 1) {
      const part = y / (tall * 0.5);
      const half = Math.round(1 + 7 * Math.sin(Math.min(1, part * 1.25) * 1.5));
      g.fillRect(lotus - half, Math.round(ground - tall * 0.5 + y), half * 2 + 1, 1);
    }
    g.fillRect(lotus + 3, Math.round(ground - tall * 0.36), 9, 2);
    masts.push([lotus, Math.round(ground - tall * 0.5) - 1]);
    [[2, 0.62], [4, 0.55], [7, 0.47], [10, 0.36], [13, 0.24]].forEach(([half, high]) => {
      g.fillRect(needle - half, Math.round(ground - tall * high), half * 2 + 1, Math.round(tall * high));
    });
    g.fillRect(needle, Math.round(ground - tall * 0.7), 1, Math.round(tall * 0.1));
    masts.push([needle, Math.round(ground - tall * 0.7) - 1]);
    for (let y = Math.round(ground - tall * 0.44); y < ground - 8; y += 5) {
      g.fillStyle = "#ff9a3a";
      if (next() > 0.35) g.fillRect(needle - 5 + Math.floor(next() * 9), y, 2, 1);
      if (next() > 0.35) g.fillRect(lotus - 4 + Math.floor(next() * 7), y, 2, 1);
    }
    for (let x = -4; x < W;) {
      const w = 11 + Math.floor(next() * 12);
      const top = clear(x, w, Math.round(ground - tall * (0.09 + next() * 0.17)));
      tower(g, x, top, w, "#1d0920", ["#ffc24a", "#ffc24a", "#ff5d7c", "#2af5ff"], 0.34);
      if (next() > 0.62) {
        g.fillStyle = "#1d0920";
        g.fillRect(x + (w >> 1), top - 9, 1, 9);
        masts.push([x + (w >> 1), top - 10]);
      }
      if (next() > 0.7) {
        g.fillStyle = pick(["#2af5ff", "#ff2f4f", "#ffe11a"]);
        g.fillRect(x, top, w, 1);
      }
      x += w + (next() > 0.8 ? 3 : 0);
    }
    const roof = Math.round(ground - 10);
    if (W > 420) {
      spray(g, Math.round(W * 0.1), roof, 1, [[8, -7], [8, -4], [7, -8], [9, -3], [5, -8]]);
      spray(g, Math.round(W * 0.88), roof, -1, [[7, -5], [6, -7], [8, -2]]);
    } else if (mode === "login") {
      spray(g, -2, roof, 1, [[8, -6], [7, -5], [6, -9], [9, -3]]);
      spray(g, W - 1, roof - 34, -1, [[6, -3], [6, -5]]);
    }
    // The metro line, in front of the houses.
    g.fillStyle = "#0b040d";
    for (let x = 6; x < W; x += 26) g.fillRect(x, ground - 5, 3, 5);
    g.fillRect(0, ground - 7, W, 3);
    g.fillStyle = "#8a1f4c";
    g.fillRect(0, ground - 7, W, 1);
  }

  const TALL = { P: "######. ####### ##...## ##...## ####### ######. ##..... ##..... ##..... ##.....", H: "##...## ##...## ##...## ##...## ####### ####### ##...## ##...## ##...## ##...##", "Á": "...###. ..###.. ....... .#####. ####### ##...## ##...## ##...## ####### ####### ##...## ##...## ##...##", "À": ".###... ..###.. ....... .#####. ####### ##...## ##...## ##...## ####### ####### ##...## ##...## ##...##", T: "######## ######## ...##... ...##... ...##... ...##... ...##... ...##... ...##... ...##...", I: "#### #### .##. .##. .##. .##. .##. .##. #### ####", L: "##.... ##.... ##.... ##.... ##.... ##.... ##.... ##.... ###### ######", "Ộ": "...#... .#####. ##...## ....... .#####. ####### ##...## ##...## ##...## ##...## ##...## ##...## ####### .#####. ....... ...##..", C: ".#####. ####### ##...## ##..... ##..... ##..... ##..... ##...## ####### .#####." };

  // A pair of couplets, the red boards on both sides of a door at Tet, here in neon.
  function board(words) {
    const letters = [...words].map((name) => (TALL[name] ? TALL[name].split(" ") : null));
    const high = letters.reduce((sum, rows) => sum + (rows ? rows.length + 2 : 4), 8);
    const draw = (dark) => sheet(21, high + 4, (g, w, h) => {
      g.fillStyle = dark ? "rgba(255,47,79,.08)" : "rgba(255,47,79,.3)";
      g.fillRect(0, 0, w, h);
      g.fillStyle = dark ? "#7c0f29" : "#ffe11a";
      g.fillRect(2, 2, w - 4, h - 4);
      g.fillStyle = dark ? "#2c0714" : "#c40f30";
      g.fillRect(3, 3, w - 6, h - 6);
      g.fillStyle = dark ? "#8a4a1a" : "#fff27a";
      let y = 7;
      letters.forEach((rows) => {
        if (!rows) { y += 4; return; }
        const left = Math.floor((w - rows[0].length) / 2);
        rows.forEach((row, down) => [...row].forEach((cell, x) => { if (cell === "#") g.fillRect(left + x, y + down, 1, 1); }));
        y += rows.length + 2;
      });
    });
    return { lit: draw(false), dark: draw(true), out: 0 };
  }

  function neon(rows) {
    return sheet(26, 24, (g) => {
      const tubes = { y: ["#ffe11a", "rgba(255,190,20,.26)"], r: ["#ff4966", "rgba(255,47,79,.3)"], c: ["#2af5ff", "rgba(42,245,255,.28)"] };
      [1, 0].forEach((tube) => rows.forEach((row, y) => [...row].forEach((name, x) => {
        if (!tubes[name]) return;
        g.fillStyle = tubes[name][tube];
        if (tube) g.fillRect(x, y, 3, 3);
        else g.fillRect(x + 1, y + 1, 1, 1);
      })));
    });
  }

  function build() {
    const before = W;
    S = window.innerWidth >= 1700 ? 4 : 3;
    W = Math.max(60, Math.ceil(window.innerWidth / S));
    falling.forEach((o) => { o.x *= W / before; });
    H = Math.max(80, Math.ceil(window.innerHeight / S));
    setSun();
    canvas.width = W;
    canvas.height = H;
    canvas.style.width = `${W * S}px`;
    canvas.style.height = `${H * S}px`;
    ctx.imageSmoothingEnabled = false;
    seed = 20261229;
    windows = []; masts = []; signs = []; cars = []; train = null;
    base = sheet(W, H, (g) => { paintSky(g); paintCity(g); });
    const side = Math.max(3, Math.round(W > 420 ? (W - 1180 / S) / 4 - 10 : W * 0.03));
    const top = Math.round(H * (mode === "login" ? 0.045 : 0.16));
    // On a phone the panels reach from side to side: boards and cat belong to the sign-in there.
    const roomy = mode === "login" || W > 420;
    signs = roomy ? [[board("PHÁT TÀI"), side, top], [board("PHÁT LỘC"), W - side - 21, top]] : [];
    signs.forEach(([sign, x, y]) => kept.push([x - 2, y - 2, x + 23, y + sign.lit.height + 2]));
    const paws = [PAW_UP, PAW_DOWN].map((paw) => neon(CAT.map((row, y) => [...row].map((name, x) => (paw[y]?.[x] && paw[y][x] !== "." ? paw[y][x] : name)).join(""))));
    cat = { paws, x: W > 420 ? W - 34 : Math.round(W * 0.76), y: ground - 34 };
    // On a short phone the boards hang down to the roofs: then the cat has no place.
    if (signs.some(([sign, x, y]) => cat.x < x + 23 && cat.x + 26 > x && cat.y < y + sign.lit.height + 3)) cat = null;
    if (place.glass?.getContext) {
      // A strip of the same city behind the name, still and dim.
      const high = 19;
      place.glass.width = W;
      place.glass.height = high;
      const g = place.glass.getContext("2d");
      g.fillStyle = "#1a0714";
      g.fillRect(0, 0, W, high);
      seed = 88;
      ["#260b22", "#300d29"].forEach((wall, layer) => {
        for (let x = -3; x < W;) {
          const w = 8 + Math.floor(next() * 9), top = high - 5 - Math.floor(next() * (layer ? 7 : 12));
          g.fillStyle = wall;
          g.fillRect(x, top, w, high);
          for (let wy = top + 2; wy < high - 1; wy += 3) {
            for (let wx = x + 2; wx < x + w - 1; wx += 3) {
              if (next() > 0.2) continue;
              g.fillStyle = pick(["#7d5226", "#7d5226", "#6d2440", "#1e6f79"]);
              g.fillRect(wx, wy, 1, 1);
            }
          }
          x += w;
        }
      });
    }
    if (falling.length > wanted()) falling.length = wanted();
  }

  // The money falls at the door only.
  function wanted() {
    return on && mode === "login" ? Math.round(12 + W / 26) : 0;
  }

  function drop(anywhere) {
    const lixi = Math.random() < 0.3;
    const near = Math.random() < 0.6;
    return {
      lixi, near, x: between(0, W), y: anywhere ? between(-10, ground) : between(-40, -12),
      speed: between(13, 24) * (near ? 1.25 : 0.8), turn: between(0, 6), spin: between(3.5, 7), sway: between(0, 6),
    };
  }

  function piece(g, o) {
    if (o.lixi) {
      const flat = Math.sin(o.turn) > -0.35;
      const picture = flat ? LIXI : LIXI_TURNED;
      const x = Math.round(o.x + Math.sin(o.sway) * 4);
      g.drawImage(picture, x, Math.round(o.y), o.near ? picture.width : Math.round(picture.width * 0.7), o.near ? picture.height : Math.round(picture.height * 0.7));
      return;
    }
    const size = o.near ? 12 : 8;
    const width = Math.abs(Math.cos(o.turn)) * size;
    if (width < size * 0.36) g.drawImage(COIN_EDGE, Math.round(o.x - size / 6), Math.round(o.y), Math.round(size / 3), size);
    else g.drawImage(COIN, Math.round(o.x - width / 2), Math.round(o.y), Math.round(width), size);
  }

  function paint() {
    ctx.drawImage(base, 0, 0);
    const beat = Math.floor(clock * 2);
    ctx.fillStyle = beat % 2 ? "#ff2f4f" : "#5b0a20";
    masts.forEach(([x, y], at) => { if (at % 2 === beat % 2 || !(at % 3)) ctx.fillRect(x, y, 1, 1); });
    cars.forEach((o) => {
      for (let tail = 0; tail < 7; tail += 1) {
        ctx.fillStyle = tail < 2 ? "#fff6ea" : o.colour;
        ctx.globalAlpha = 1 - tail / 8;
        ctx.fillRect(Math.round(o.x - tail * Math.sign(o.speed)), o.y, 1, 1);
      }
      ctx.globalAlpha = 1;
    });
    signs.forEach(([sign, x, y]) => {
      ctx.fillStyle = "#0b040d";
      ctx.fillRect(x + 5, 0, 1, y + 2);
      ctx.fillRect(x + 15, 0, 1, y + 2);
      ctx.drawImage(sign.out > 0 ? sign.dark : sign.lit, x, y);
    });
    if (cat) {
      ctx.fillStyle = "#0b040d";
      ctx.fillRect(cat.x + 4, cat.y + 23, 1, ground - cat.y - 28);
      ctx.fillRect(cat.x + 17, cat.y + 23, 1, ground - cat.y - 28);
      ctx.drawImage(cat.paws[Math.floor(clock * 2.2) % 2], cat.x, cat.y);
    }
    if (train) {
      for (let car = 0; car < 4; car += 1) {
        const x = Math.round(train.x) - car * 17;
        ctx.fillStyle = "#d9cfe0";
        ctx.fillRect(x, ground - 13, 16, 6);
        ctx.fillStyle = "#ff2f4f";
        ctx.fillRect(x, ground - 9, 16, 1);
        ctx.fillStyle = "#2af5ff";
        for (let hole = 0; hole < 4; hole += 1) ctx.fillRect(x + 1 + hole * 4, ground - 12, 2, 2);
      }
    }
    falling.forEach((o) => {
      const free = kept.every(([left, top, right, bottom]) => o.x + 9 < left || o.x - 6 > right || o.y + 12 < top || o.y > bottom);
      if (free) piece(ctx, o);
    });
    // The river: the picture above, turned over, row by row, and darker with every row.
    for (let row = 0; row < H - ground; row += 1) {
      const from = Math.max(0, Math.round(ground - 1 - row * 1.7));
      const shift = Math.round(Math.sin(row * 0.8 + clock * 2.1) * (0.6 + row * 0.06));
      ctx.drawImage(canvas, 0, from, W, 1, shift, ground + row, W, 1);
    }
    ctx.fillStyle = "rgba(9,4,14,.5)";
    ctx.fillRect(0, ground, W, H - ground);
    if (mode !== "login") {
      // While one works, the scene steps back behind the panels.
      ctx.fillStyle = "rgba(9,4,14,.44)";
      ctx.fillRect(0, 0, W, H);
      // The couplets and the cat keep some of their gold beside the board.
      ctx.globalAlpha = 0.4;
      signs.forEach(([sign, x, y]) => ctx.drawImage(sign.lit, x, y));
      if (cat) ctx.drawImage(cat.paws[0], cat.x, cat.y);
      ctx.globalAlpha = 1;
    }
    paintFront();
  }

  // The coins thrown by a tap on the name: a layer of its own in front, only while they fly.
  function paintFront() {
    if (!thrown.length) { front?.remove(); front = null; return; }
    if (!front) {
      front = document.createElement("canvas");
      front.className = "decor-front";
      front.setAttribute("aria-hidden", "true");
      document.body.append(front);
    }
    if (front.width !== W || front.height !== H) {
      front.width = W;
      front.height = H;
      front.style.width = canvas.style.width;
      front.style.height = canvas.style.height;
    }
    const g = front.getContext("2d");
    g.imageSmoothingEnabled = false;
    g.clearRect(0, 0, W, H);
    thrown.forEach((o) => piece(g, o));
  }

  function step(dt) {
    clock += dt;
    if (windows.length && Math.random() < 0.3) {
      const [x, y, tone, wall] = windows[Math.floor(Math.random() * windows.length)];
      const g = base.getContext("2d");
      g.fillStyle = Math.random() < 0.55 ? tone : wall;
      g.fillRect(x, y, 1, 2);
    }
    signs.forEach(([sign]) => {
      sign.out = sign.out > 0 ? sign.out - dt : Math.random() < 0.004 ? between(0.05, 0.16) : 0;
    });
    if (!train && Math.random() < 0.004) train = { x: -4 };
    if (train) { train.x += 46 * dt; if (train.x - 60 > W) train = null; }
    if (cars.length < 3 && Math.random() < 0.012) {
      const back = Math.random() < 0.5;
      cars.push({ x: back ? W + 6 : -6, y: Math.round(between(ground * 0.2, ground * 0.62)), speed: (back ? -1 : 1) * between(16, 40), colour: back ? "#ff2f4f" : "#2af5ff" });
    }
    cars = cars.filter((o) => { o.x += o.speed * dt; return o.x > -12 && o.x < W + 12; });
    while (falling.length < wanted()) falling.push(drop(false));
    falling.forEach((o) => {
      o.y += o.speed * dt; o.turn += o.spin * dt; o.sway += 1.7 * dt;
      if (o.y > ground - 4) Object.assign(o, drop(false));
    });
    if (falling.length > wanted()) falling.length = wanted();
    thrown = thrown.filter((o) => {
      o.vy += 260 * dt; o.x += o.vx * dt; o.y += o.vy * dt; o.turn += o.spin * dt;
      return o.y < H + 14;
    });
  }

  function frame(t) {
    raf = window.requestAnimationFrame(frame);
    if (t - last < (mode === "login" ? 80 : 40)) return; // twelve pictures a second at the door
    const dt = Math.min(0.12, (t - last) / 1000 || 0.08);
    last = t;
    step(dt);
    if (mode === "login") paint();
    else {
      // Only coins thrown by the owner's own tap move here; then everything rests again.
      paintFront();
      if (!thrown.length) run();
    }
  }

  function run() {
    window.cancelAnimationFrame(raf);
    raf = 0;
    if (document.hidden) { paint(); return; }
    if (calm.matches || (mode !== "login" && !thrown.length)) {
      if (falling.length !== wanted()) falling = Array.from({ length: wanted() }, () => drop(true));
      paint();
      return;
    }
    raf = window.requestAnimationFrame(frame);
  }

  let timer = 0;
  window.addEventListener("resize", () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => {
      // A phone's address bar comes and goes while one scrolls: that alone is no new scene.
      if (Math.ceil(window.innerWidth / S) === W && Math.abs(Math.ceil(window.innerHeight / S) - H) < 42) return;
      build();
      run();
    }, 160);
  });
  document.addEventListener("visibilitychange", run);
  calm.addEventListener?.("change", run);
  document.fonts?.ready?.then(() => { if (mode === "login") { build(); run(); } });
  build();
  falling = Array.from({ length: wanted() }, () => drop(true));
  run();
  return {
    setMode(name) {
      const wanting = name === "login" ? "login" : "work";
      if (wanting === mode) return;
      mode = wanting;
      build();
      run();
    },
    setOn(wanting) { on = Boolean(wanting); run(); },
    burst(x, y) {
      if (calm.matches || thrown.length > 80) return;
      for (let i = 0; i < 26; i += 1) {
        thrown.push({ lixi: i % 6 === 0, near: true, x: x / S, y: y / S, vx: between(-95, 95), vy: between(-170, -60), turn: between(0, 6), spin: between(6, 13), sway: 0 });
      }
      run();
    },
  };
}
// DECOR-END

// The decoration stands behind the panels and knows nothing of the app: it is told whether the
// sign-in is open, whether it may rain, where the sign-in's blocks and the header's glass stand,
// and where the header's name was tapped. Nothing that shows
// an analysis, a receipt, an error or a figure may call it. A browser that cannot draw it gets the
// page without it.
let decor = { setMode() {}, setOn() {}, burst() {} };
try {
  decor = createDecor(document.querySelector("#decor"), {
    sign: document.querySelector("#sign"),
    door: document.querySelector("#loginForm"),
    glass: document.querySelector("#glass"),
  });
} catch {
  // Only the picture is missing.
}

const moneyRainKey = "ucpe_money_rain";

function setMoneyRain(on) {
  document.querySelector("#rainSwitch").setAttribute("aria-pressed", String(on));
  decor.setOn(on);
}

function moneyRainWanted() {
  try {
    return localStorage.getItem(moneyRainKey) !== "off";
  } catch {
    return true;
  }
}

document.querySelector("#rainSwitch").addEventListener("click", () => {
  const on = document.querySelector("#rainSwitch").getAttribute("aria-pressed") !== "true";
  setMoneyRain(on);
  try {
    localStorage.setItem(moneyRainKey, on ? "on" : "off");
  } catch {
    // The choice then lasts until the page is closed.
  }
});

document.querySelector("#brand").addEventListener("click", () => {
  const name = document.querySelector("#brand").getBoundingClientRect();
  decor.burst(name.left + name.width / 2, name.top + name.height / 2);
});

setMoneyRain(moneyRainWanted());
watchVietnamese();
showBoardWords();
drawStartHint();
setChosenCoins([]);
takeCoinsFromAddress(window.location.search, window.location.hash);
void loadBuildFingerprint();
updatePersistenceStatus("UNKNOWN");
updateDevModeUx({ enabled: false, configured: false });
void restoreSession();
