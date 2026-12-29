const sessionStatus = document.querySelector("#sessionStatus");
const loginPanel = document.querySelector("#loginPanel");
const loginStatus = document.querySelector("#loginStatus");
const workspace = document.querySelector("#workspace");
const overviewTemplate = document.querySelector("#overviewTemplate");
const singleResult = document.querySelector("#singleResult");
const detailPanel = document.querySelector("#detailPanel");
const refreshButton = document.querySelector("#refreshButton");
const lastRefreshed = document.querySelector("#lastRefreshed");
const persistenceStatusBadge = document.querySelector("#persistenceStatusBadge");
const devModeStatus = document.querySelector("#devModeStatus");
const watchlistStorageKey = "ucpe_watchlist_symbols";
const heatLegend = "Signal heat — not risk";
const modelReadinessCopy =
  "Model readiness: Heuristic (uncalibrated) — not validated.";
const UCPE_FRONTEND_BUILD = "ops-ka1-build-fingerprint";
const calibrationDiagnosticsCacheTtlMs = 60000;
const singleTimeframes = ["15m", "1H", "4H", "1D", "1W", "1M"];
const tacticalTimeframes = ["15m", "1H", "4H"];
const regimeTimeframes = ["1D", "1W", "1M"];
const fallbackTimeframeRoles = {
  "15m": {
    role: "TACTICAL_TIMING",
    tactical: true,
    rawProbabilityHidden: false,
  },
  "1H": {
    role: "TACTICAL_SWING_BRIDGE",
    tactical: true,
    rawProbabilityHidden: false,
  },
  "4H": {
    role: "SETUP_QUALITY",
    tactical: true,
    rawProbabilityHidden: false,
  },
  "1D": {
    role: "SWING_CONTEXT",
    tactical: false,
    rawProbabilityHidden: false,
  },
  "1W": {
    role: "REGIME_CONTEXT",
    tactical: false,
    rawProbabilityHidden: true,
  },
  "1M": {
    role: "MACRO_BACKDROP",
    tactical: false,
    rawProbabilityHidden: true,
  },
};
const singlePayloads = new Map();
const watchlistPayloads = new Map();
const refreshCooldownMs = 15000;
let refreshReadyAt = 0;
let refreshTimer = null;
let analysisActive = false;
let lastBatchRequest = null;
let currentWatchlistSymbol = null;
let calibrationDiagnosticsCache = null;
let calibrationDiagnosticsCachedAt = 0;
let calibrationDiagnosticsRequest = null;
let recentRuns = [];
let recentRunsSource = null;
let sessionGeneration = 0;
const scoreHeatBands = [
  {
    min: 86,
    max: 100,
    level: "Extreme / Burning",
    mainColor: "#FF1A1A",
    className: "heat-extreme",
  },
  { min: 71, max: 85, level: "Very Hot", mainColor: "#F43F3F", className: "heat-very-hot" },
  { min: 56, max: 70, level: "Hot", mainColor: "#DC2626", className: "heat-hot" },
  { min: 41, max: 55, level: "Warm", mainColor: "#9F3A3A", className: "heat-warm" },
  { min: 21, max: 40, level: "Low", mainColor: "#5A4545", className: "heat-low" },
  { min: 0, max: 20, level: "Cold / Neutral", mainColor: "#374151", className: "heat-cold" },
];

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

  // How hot a reading is. Not a risk level.
  "Signal heat — not risk": "Độ nóng của tín hiệu — không phải rủi ro",
  "Signal heat (not risk)": "Độ nóng của tín hiệu (không phải rủi ro)",
  "Extreme / Burning": "Cực nóng",
  "Very Hot": "Rất nóng",
  Hot: "Nóng",
  Warm: "Ấm",
  Low: "Thấp",
  "Cold / Neutral": "Lạnh hoặc trung tính",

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
    "Chưa xác lập được khả năng đoán hướng giá cho công thức và khung giờ này. Kết luận và số đếm của nó không được giữ trong lịch sử.",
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
  Blocked: "Đang chặn",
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
  "News disabled in METRICS_ONLY.": "Lần này không đọc tin tức.",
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
  "Directional edge is unavailable.": "Không có số chênh lệch giữa lên và xuống.",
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
  "Advanced (uncalibrated context)": "Xem thêm (số tham khảo chưa hiệu chuẩn)",
  "Uncalibrated context. Treat these values as informational only.":
    "Số tham khảo chưa hiệu chuẩn. Chỉ xem như thông tin tham khảo.",
  "Timeframe role": "Vai trò của khung giờ",
  Tactical: "Khung ngắn hạn",
  "Raw probability secondary": "Các phần trăm chỉ là phần phụ",
  Interpretation: "Cách đọc",
  Setup: "Khung giờ",
  "Model readiness": "Mức sẵn sàng của công thức",
  Source: "Nguồn",
  Gate: "Bước kiểm tra",
  Heat: "Độ nóng",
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
  "macro backdrop": "bối cảnh nhiều tháng",
  "unspecified context": "bối cảnh chung",
  "role unavailable": "không có vai trò",
  "Backend timeframe role description unavailable.": "Không có mô tả vai trò của khung giờ này.",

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
  "Re-analyze": "Phân tích lại",
  "Re-analyzing...": "Đang phân tích…",
  Refresh: "Tải lại",
  "Refresh status": "Tải lại tình trạng",
  "Refresh failed": "Tải lại không thành công",
  "last refreshed: never": "Chưa làm mới lần nào",
  Loading: "Đang tải",
  "Awaiting backend analysis.": "Đang chờ kết quả phân tích.",
  Error: "Lỗi",
  "Analysis failed.": "Phân tích không thành công.",
  "Request failed": "Yêu cầu không thành công",
  "Response was not valid JSON.": "App trả lời sai định dạng. Hãy thử lại.",
  "Tactical Horizon Matrix": "Các khung ngắn hạn",
  "Backend timing and setup views.": "Cách app nhìn thời điểm và điều kiện trong ngắn hạn.",
  "Regime Context": "Các khung dài hạn",
  "Higher-horizon context, not an equal tactical forecast.":
    "Bối cảnh dài hơn, không phải dự báo ngang hàng với khung ngắn.",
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
  "Open latest analysis": "Mở lần phân tích gần nhất",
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
  "Batch item could not be analyzed.": "Không phân tích được coin này.",
  "Batch request was not accepted. Enter at least one symbol and try again.":
    "Yêu cầu không được chấp nhận. Hãy nhập ít nhất một coin rồi thử lại.",
  "Batch analysis is temporarily unavailable. Try again shortly.":
    "Tạm thời chưa phân tích được. Hãy thử lại sau ít phút.",
  "Enter at least one symbol to run batch analysis.": "Hãy nhập ít nhất một coin để phân tích.",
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
  [
    /^(last refreshed|history reloaded|status refreshed) at (\d{2}:\d{2}:\d{2}) \(UTC\+07\)$/,
    (m) =>
      `${{ "last refreshed": "Làm mới", "history reloaded": "Đã tải lại lịch sử", "status refreshed": "Đã tải lại tình trạng" }[m[1]]} lúc ${m[2]} (giờ Việt Nam)`,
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
  [
    /^(LIVE DATA|DEMO DATA|DATA UNAVAILABLE|DEGRADED DATA) - (\S+)$/,
    (m) =>
      `${{ "LIVE DATA": "DỮ LIỆU THẬT", "DEMO DATA": "DỮ LIỆU THỬ", "DATA UNAVAILABLE": "KHÔNG CÓ DỮ LIỆU", "DEGRADED DATA": "DỮ LIỆU YẾU" }[m[1]]} - ${m[2]}`,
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
      return `Các sàn báo giá lệch nhau quá mức cho phép${facts.length ? ` (${facts.join("; ")})` : ""}.${m[3] ? ` App dùng giá của ${m[3]}.` : ""}`;
    },
  ],
  [/^Decision view: (.+)$/, (m) => `Kết luận của app: ${viPart(m[1])}`],
  [
    /^([A-Z0-9_]+) · (Live data|Not live data)$/,
    (m) => `${VI_SOURCES[m[1]] ?? m[1]} · ${viPart(m[2])}`,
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
  [
    /^Directional edge is (-?[\d.]+…?) from existing probability values\.$/,
    (m) => `Chênh lệch giữa lên và xuống là ${m[1]}, tính từ các phần trăm đã có.`,
  ],
  [/^Existing trend label is (\S+)\.$/, (m) => `Nhãn xu hướng đang có: ${m[1]}.`],
  [/^Existing regime is (\S+)\.$/, (m) => `Trạng thái đang có: ${m[1]}.`],
  [/^Reliability status is (\S+)\.$/, (m) => `Tình trạng độ tin cậy: ${viPart(m[1])}.`],
  [/^Evidence: ([a-z0-9_.]+(?:, [a-zA-Z0-9_.]+)*)$/i, (m) => `Lấy từ: ${m[1]}`],
  [
    /^(\w+) is interpreted as ([a-z ]+); it does not change the underlying probability values\.$/,
    (m) => `Khung ${m[1]} dùng để ${viPart(m[2])}; điều này không đổi các phần trăm.`,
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
    /^(Re-analyze|Refresh|Refresh status) \((\d+)s\)$/,
    (m) => `${viPart(m[1])} (chờ ${m[2]} giây)`,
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
  [/^Last analyzed: (.+)$/, (m) => `Phân tích gần nhất: ${viPart(m[1])}`],
  [/^Primary timeframe: (\S+)$/, (m) => `Khung giờ: ${m[1]}`],
  [/^(\S+) Watchlist Symbol View$/, (m) => `${m[1]}: cả sáu khung giờ`],
  [
    /^(?:Item (\d+)|Batch item)(?: \((.+?)\))?: (.+?)(?: \(Code: ([A-Z0-9_]+)\))?$/,
    (m) => {
      const which = m[1] === undefined ? "Coin" : `Coin số ${m[1]}`;
      return `${which}${m[2] ? ` (${m[2]})` : ""}: ${viPart(m[3])}${m[4] ? ` (Mã lỗi: ${m[4]})` : ""}`;
    },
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

function showPanel(name) {
  for (const button of document.querySelectorAll(".tab")) {
    const open = button.dataset.tab === name;
    button.classList.toggle("active", open);
    if (open) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  for (const panel of ["single", "batch", "watchlist", "recent", "dev"]) {
    document.querySelector(`#${panel}Panel`).classList.toggle("hidden", panel !== name);
  }
  hideDetail();
  if (name === "watchlist") {
    loadWatchlist();
  }
  if (name === "recent") {
    loadRecentRuns();
  }
  updateRefreshButton();
}

function setLoading(id, active) {
  document.querySelector(id).classList.toggle("hidden", !active);
}

function setAnalysisActive(active) {
  analysisActive = active;
  updateRefreshButton();
  updateSubmitButtons();
}

// One press, one run: while an analysis runs, neither form's button takes another (a double tap on
// a phone would have every coin analysed, and stored, twice).
function updateSubmitButtons() {
  document.querySelector("#batchSubmit").disabled = analysisActive || !batchCoins.length;
  document.querySelector("#singleForm button").disabled = analysisActive;
}

function refreshActionLabel() {
  const tab = activeTabName();
  if (tab === "recent") return "Refresh";
  if (tab === "dev") return "Refresh status";
  return "Re-analyze";
}

// The tabs that analyse have nothing to repeat before their first result (their own button starts
// one), so the button is not shown there. On the other tabs it loads the list or the status again.
const tabsToRepeat = new Set();

function updateRefreshButton() {
  const now = Date.now();
  const tab = activeTabName();
  const repeats = !["batch", "single"].includes(tab) || tabsToRepeat.has(tab);
  refreshButton.classList.toggle("hidden", !repeats);
  const cooldownActive = now < refreshReadyAt;
  refreshButton.disabled = analysisActive || cooldownActive || workspace.classList.contains("hidden");
  if (analysisActive) {
    refreshButton.textContent = "Re-analyzing...";
  } else if (cooldownActive) {
    refreshButton.textContent = `${refreshActionLabel()} (${Math.ceil((refreshReadyAt - now) / 1000)}s)`;
  } else {
    refreshButton.textContent = refreshActionLabel();
  }
  if (refreshTimer) {
    clearTimeout(refreshTimer);
    refreshTimer = null;
  }
  if (cooldownActive) {
    refreshTimer = setTimeout(updateRefreshButton, 1000);
  }
}

function startRefreshCooldown() {
  refreshReadyAt = Date.now() + refreshCooldownMs;
  updateRefreshButton();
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

function formatVietnamClock(value) {
  const parts = vietnamTimeParts(value);
  if (!parts) return String(value ?? "");
  return `${parts.hour}:${parts.minute}:${parts.second} (${parts.offset})`;
}

function markRefreshed(label = "last refreshed") {
  lastRefreshed.textContent = `${label} at ${formatVietnamClock(new Date())}`;
  startRefreshCooldown();
}

function activeTabName() {
  return document.querySelector(".tab.active")?.dataset.tab || "single";
}

function dataBannerText(display = {}) {
  if (display.is_live_data) {
    return `LIVE DATA - ${display.data_source}`;
  }
  if (display.data_source === "FIXTURE_DEMO") {
    return `DEMO DATA - ${display.data_source}`;
  }
  if (display.data_source === "UNAVAILABLE") {
    return `DATA UNAVAILABLE - ${display.data_source}`;
  }
  return `DEGRADED DATA - ${display.data_source || "DEGRADED"}`;
}

function formatNumber(value, digits = 2) {
  if (typeof value !== "number" || Number.isNaN(value)) {
    return "n/a";
  }
  return value.toFixed(digits);
}

function formatPct(value) {
  return `${formatNumber(value)}%`;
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

function getScoreHeatBand(score) {
  const value = typeof score === "number" && Number.isFinite(score) ? score : 0;
  const safeScore = Math.max(0, Math.min(100, value));
  return (
    scoreHeatBands.find((band) => safeScore >= band.min && safeScore <= band.max) ||
    scoreHeatBands[scoreHeatBands.length - 1]
  );
}

function firstReason(payload) {
  const display = payload.frontend_display || {};
  const blockingReasons = Array.isArray(display.blocking_reasons)
    ? display.blocking_reasons
        .map((reason) => {
          const headline = typeof reason?.headline === "string" ? reason.headline : "";
          const detail = typeof reason?.detail === "string" ? reason.detail : "";
          return [headline, detail].filter(Boolean).join(": ");
        })
        .filter(Boolean)
    : [];
  const candidates = [
    ...(blockingReasons.length ? blockingReasons : display.key_reasons || []),
    ...(display.data_quality_warnings || []),
    ...(display.execution_warnings || []),
    ...(display.news_warnings || []),
  ];
  return candidates.find(Boolean) || "OK";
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

function decisionDataBanner(data = {}) {
  if (data.state === "OK") {
    return `LIVE DATA - ${data.data_source}`;
  }
  if (data.state === "DEMO") {
    return `DEMO DATA - ${data.data_source}`;
  }
  if (data.state === "UNAVAILABLE") {
    return `DATA UNAVAILABLE - ${data.data_source || "UNAVAILABLE"}`;
  }
  return `DEGRADED DATA - ${data.data_source || "DEGRADED"}`;
}

function decisionDataText(data = {}) {
  const age = Number.isFinite(data.latest_candle_age_seconds)
    ? ` Latest candle ${data.latest_candle_age_seconds}s old.`
    : "";
  return data.summary ? `${data.state}: ${data.summary}${age}` : data.state || "n/a";
}

// Wherever the legacy display repeats data health or probabilities, it defers to the view: the
// view's data banner, and no percentage at all when the view holds no assessment.
function dataBannerFor(payload) {
  const view = decisionViewOf(payload);
  return view ? decisionDataBanner(view.data) : dataBannerText(payload?.frontend_display || {});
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
  storage.receipt = "en";
  const chances = part === "other" ? [] : [
    [
      "In band (inside the decision band)",
      notAssessed
        ? NOT_ASSESSED_TEXT
        : `${formatFractionPct(range.in_band_frac)} (band ±${formatFractionPct(range.decision_band_frac)})`,
    ],
    ["Up (above the band)", notAssessed ? "Not assessed" : formatFractionPct(range.up_frac)],
    ["Down (below the band)", notAssessed ? "Not assessed" : formatFractionPct(range.down_frac)],
  ];
  if (part === "reference") return chances;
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
  return part === "other"
    ? [...context, ...evidence]
    : [...context, storage, ...chances, ...evidence];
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
function savedRunRows(payload, saved) {
  const time = saved.time || {};
  const range = saved.range || {};
  const evidence = saved.evidence || {};
  const notAssessed = range.assessed === false;
  const asset = payload.normalized_symbol || payload.symbol;
  const venue = savedValue(saved.venue, (kept) => VENUE_LABELS[kept] || kept);
  const band = range.decision_band_frac;
  const banded = band === null || band === undefined ? "" : ` (band ±${formatFractionPct(band)})`;
  return [
    // A value the record does not hold is said on a row of its own, never inside another value.
    ...(saved.venue
      ? [["Asset · venue", `${asset} · ${venue}`]]
      : [["Asset", asset], ["Venue", venue]]),
    ["Reference close (Vietnam)", savedValue(time.reference_close_utc || null, formatVietnamTime)],
    ["Reference close (UTC)", savedValue(time.reference_close_utc)],
    ["Horizon end (Vietnam)", savedValue(time.horizon_end_utc || null, formatVietnamTime)],
    ["Horizon end (UTC)", savedValue(time.horizon_end_utc)],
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

// The block of a reopened run: what its percentages are, its gate authority (built by the backend
// when the run was read), then what the stored record holds. Every sentence is the backend's.
function renderSavedRun(payload, saved) {
  const gates = gateView(saved.gates);
  const range = saved.range || {};
  const sentence = (text, className) => (backendText(text) ? [textBlock("p", text, className)] : []);
  const referenceBlock = renderReferenceDisplay(saved.reference);
  return section("Saved analysis", [
    ...sentence(range.explanation, "decision-detail"),
    ...(referenceBlock ? [referenceBlock] : []),
    // Without a readable gate result, the backend's note stands in the summary's place, in the
    // neutral style: never the risk or the amber one (the release-prep review's minor M-4).
    ...(gates
      ? [...gateFramingBlocks(gates), ...gateDetailList(gates)]
      : sentence(saved.gates_note, `decision-gate-note ${GATE_ALERT_CLASSES.NEUTRAL}`)),
    keyValueTable(savedRunRows(payload, saved)),
    ...sentence(range.meaning, "muted"),
    ...sentence(saved.cost?.label, "muted"),
  ]);
}

// The save receipt (owner ruling D4; plan §14.2 item 4). Whether an analysis was saved is known
// only after its response. So once a live analysis is shown, the backend is asked for that
// analysis's receipt, and the state it gives replaces the request-time text of the analysis's
// Storage row. Nothing is worked out here: the row shows the backend's state, or stays as it was.
// PROVISIONAL wording, pending the owner's approval.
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
// While the backend says PENDING: one further try after each of these delays, and no more.
const SAVE_RECEIPT_RETRY_DELAYS_MS = [1000, 2000, 4000];
const CARD_RECEIPT_TEXT = {
  SAVED: "Đã lưu",
  PENDING: "Đang lưu, chưa xác nhận",
  FAILED:
    "CHƯA XÁC NHẬN ĐÃ LƯU. Kết quả này có thể mất khỏi lịch sử sau khi app khởi động lại.",
  NOT_RETAINED: "Không lưu: chưa cài nơi lưu trữ",
};
// The comparison table's narrow column says a served reference's SAVED in short; its card and its
// detail keep the backend's whole sentence. PROVISIONAL wording, pending the owner's approval.
const TABLE_REFERENCE_SAVED_TEXT = "Giữ tạm trong phiên app này, có thể mất khi app khởi động lại.";
// surface -> place -> watch. A surface is the element whose cards are replaced together. A place
// is where one card sits in it (a timeframe, a run, the panel): it shows one analysis at a time.
const saveReceiptWatches = new Map();

// The text of a receipt the backend gave for this run, or null when the answer is not one this
// screen can show: no answer, another schema version, another run's receipt, an unknown state.
// `language` is the cell's own: "en" (the detail), "vi" (a card), "vi-table" (the comparison table).
function saveReceiptText(receipt, runId, payload = {}, language = "en") {
  if (
    !receipt ||
    receipt.schema_version !== SAVE_RECEIPT_SCHEMA_VERSION ||
    receipt.run_id !== runId ||
    typeof receipt.state !== "string" ||
    !Object.prototype.hasOwnProperty.call(SAVE_RECEIPT_TEXT, receipt.state)
  ) {
    return null;
  }
  if (
    receipt.state === "SAVED" &&
    payload.reference_state?.status === "SERVED" &&
    typeof payload.reference_state.display?.history_line === "string" &&
    payload.reference_state.display.history_line.trim()
  ) {
    return language === "vi-table"
      ? TABLE_REFERENCE_SAVED_TEXT
      : payload.reference_state.display.history_line;
  }
  const vietnamese = language === "vi" || language === "vi-table";
  return (vietnamese ? CARD_RECEIPT_TEXT : SAVE_RECEIPT_TEXT)[receipt.state];
}

// The only place that asks for a receipt: for a card, for the detail and for the overview.
function requestSaveReceipt(payload) {
  return sessionApi(`/v1/analyze/receipt/${encodeURIComponent(payload.run_id)}`);
}

// The value cell of the Storage row among the decision-view rows rendered under a node, or null.
function storageValueCell(container) {
  return container.querySelector("[data-save-receipt]");
}

// Stops the receipt watches of what is being replaced, one place of a surface or all of it: no
// timer outlives its card, and an answer still on its way is ignored.
function cancelSaveReceipts(surface, place = null) {
  const watches = saveReceiptWatches.get(surface);
  for (const [watched, watch] of [...(watches || [])]) {
    if (place !== null && watched !== place) {
      continue;
    }
    watch.stopped = true;
    if (watch.timer !== null) {
      clearTimeout(watch.timer);
    }
    watches.delete(watched);
  }
}

// The same for every surface, when the operator's data is cleared.
function cancelAllSaveReceipts() {
  for (const surface of saveReceiptWatches.keys()) {
    cancelSaveReceipts(surface);
  }
}

// The receipts of the analyses a surface now shows as cards: each card asks for its own, and the
// comparison table's cell for the same run shows the same answer without asking again.
function watchSaveReceipts(surface, payloads) {
  cancelSaveReceipts(surface);
  for (const card of surface.querySelectorAll(".timeframe-card")) {
    const payload = payloads.find((item) => item.run_id && item.run_id === card.dataset.runId);
    if (payload) {
      const compared = [...surface.querySelectorAll("[data-compare-run]")].filter(
        (cell) => cell.getAttribute("data-compare-run") === payload.run_id,
      );
      watchSaveReceipt(surface, payload.run_id, payload, card, compared);
    }
  }
}

// Asks for the receipt of one analysis that is now shown, and shows its state in that analysis's
// Storage row. Bounded: one request, and while the backend says PENDING one further try per entry
// of SAVE_RECEIPT_RETRY_DELAYS_MS. Each try schedules at most the next; nothing polls. Without a
// Storage row nothing is asked: a run reopened from history has no decision view, so no such row.
// `compared` are further cells that show this analysis's receipt, each in its own language.
function watchSaveReceipt(surface, place, payload, container, compared = []) {
  // Whatever this place showed before is replaced: its watch ends.
  cancelSaveReceipts(surface, place);
  const storageCell = payload.run_id ? storageValueCell(container) : null;
  if (!storageCell) {
    return;
  }
  const watch = { timer: null, stopped: false };
  if (!saveReceiptWatches.has(surface)) {
    saveReceiptWatches.set(surface, new Map());
  }
  saveReceiptWatches.get(surface).set(place, watch);
  const ask = async (attempt) => {
    watch.timer = null;
    let receipt = null;
    try {
      receipt = await requestSaveReceipt(payload);
    } catch {
      // The request failed or the run is unknown (404): there is no receipt to show.
      receipt = null;
    }
    if (watch.stopped) {
      return;
    }
    const known = saveReceiptText(receipt, payload.run_id, payload) !== null;
    for (const cell of known ? [storageCell, ...compared] : []) {
      const language = cell.getAttribute("data-save-receipt");
      const text = saveReceiptText(receipt, payload.run_id, payload, language);
      cell.textContent = text;
    }
    const delay = SAVE_RECEIPT_RETRY_DELAYS_MS[attempt];
    if (!known || receipt.state !== "PENDING" || delay === undefined) {
      saveReceiptWatches.get(surface).delete(place);
      return;
    }
    watch.timer = setTimeout(() => void ask(attempt + 1), delay);
  };
  void ask(0);
}

function overviewCard(payload) {
  const node = overviewTemplate.content.firstElementChild.cloneNode(true);
  const display = payload.frontend_display;
  const view = decisionViewOf(payload);
  const timeframe = payload.timeframes?.primary || "n/a";
  const heatBand = getScoreHeatBand(display.total_score);
  const servedReference = payload.decision_brief?.probability_type === "DESCRIPTIVE_REFERENCE_6BAR_INSIDE_BAND_FREQUENCY";
  node.classList.add("timeframe-card");
  const screen = payload.first_screen && firstScreenOf(payload);
  if (!screen && !servedReference) node.classList.add(heatBand.className);
  node.dataset.timeframeCard = timeframe;
  if (payload.run_id) {
    // Whose card this is, so its save receipt reaches its own Storage row.
    node.dataset.runId = payload.run_id;
  }
  if (!screen && !servedReference) {
    node.style.setProperty("--heat-main", heatBand.mainColor);
    node.style.setProperty("--heat-border", heatBand.mainColor);
  }
  node.querySelector("h2").textContent = `${payload.normalized_symbol} · ${
    display.horizon_approx_label || timeframe
  }`;
  if (screen) {
    node.replaceChildren(node.querySelector("header"));
    return fillFirstCard(node, payload, screen, timeframeRoleFor(payload, timeframe), heatBand);
  }
  const demoBanner = document.createElement("p");
  demoBanner.className = "demo-banner";
  demoBanner.textContent = view ? decisionDataBanner(view.data) : dataBannerText(display);
  node.insertBefore(demoBanner, node.querySelector("dl"));
  const referenceBrief = payload.decision_brief;
  if (servedReference && backendText(referenceBrief.uncalibrated_banner)) {
    const referenceLabel = document.createElement("p");
    referenceLabel.className = "model-readiness";
    referenceLabel.textContent = referenceBrief.uncalibrated_banner;
    if (referenceLabel.textContent) {
      node.insertBefore(referenceLabel, node.querySelector("dl"));
    }
  }
  if (view) {
    const headline = document.createElement("p");
    headline.className = "decision-headline";
    headline.dataset.decisionState = view.state;
    headline.textContent = view.headline;
    node.insertBefore(headline, node.querySelector("dl"));
    // The view's own sentence says what its state means (owner ruling CLASS-B-4=A).
    const sentence = document.createElement("p");
    sentence.className = "decision-detail";
    sentence.textContent = view.detail;
    node.insertBefore(sentence, node.querySelector("dl"));
    for (const line of gateFramingBlocks(gateViewOf(payload))) {
      node.insertBefore(line, node.querySelector("dl"));
    }
  }
  const heatRow = ["Signal heat (not risk)", heatBand.level];
  // The heat is a reading of the percentages: none is shown where the view assesses none.
  const viewHeat = notAssessedByView(payload) || servedReference ? [] : [heatRow];
  const values = view ? [...decisionViewRows(payload, view), ...viewHeat] : [
    [dispositionLabel(null), display.disposition],
    ["Score", display.total_score],
    ["Setup", display.timeframe_label || timeframe],
    ["Horizon", display.horizon_label || "multi-bar horizon"],
    ["Up", formatPct(display.prob_up_pct)],
    ["Down", formatPct(display.prob_down_pct)],
    ["In band", formatPct(display.prob_timeout_pct)],
    ["Model readiness", display.model_readiness_label || modelReadinessCopy],
    ["Data", display.is_live_data ? "LIVE" : display.data_source],
    ["Source", display.data_source],
    ["Gate", firstReason(payload)],
    ["Heat", heatBand.level],
  ];
  appendDefinitionRows(node.querySelector("dl"), values);
  const note = node.querySelector(".news-note");
  note.textContent =
    payload.analysis_mode === "METRICS_ONLY"
      ? "News disabled in METRICS_ONLY."
      : payload.news_addon_state.status;
  node.querySelector(".detail-button").addEventListener("click", () => openDetail(payload));
  node.addEventListener("click", (event) => {
    if (event.target.closest("button")) {
      return;
    }
    openDetail(payload);
  });
  return node;
}


function loadingCard(timeframe) {
  const node = document.createElement("article");
  node.className = "result-card timeframe-card loading-card note-frame";
  node.dataset.timeframeCard = timeframe;
  node.innerHTML = `
    <header><h2>${timeframe}</h2><span class="badge">Loading</span></header>
    <p class="muted">Awaiting backend analysis.</p>
    <p class="heat-mini">${heatLegend}</p>
  `;
  return node;
}

function errorCard(timeframe, error) {
  const node = document.createElement("article");
  node.className = "result-card timeframe-card error-card note-frame";
  node.dataset.timeframeCard = timeframe;
  const header = document.createElement("header");
  const heading = document.createElement("h2");
  const badge = document.createElement("span");
  const message = document.createElement("p");
  const heat = document.createElement("p");
  heading.textContent = timeframe;
  badge.className = "badge danger";
  badge.textContent = "Error";
  message.textContent = error.message || "Analysis failed.";
  heat.className = "heat-mini";
  heat.textContent = heatLegend;
  header.append(heading, badge);
  node.append(header, message, heat);
  return node;
}

function timeframeRoleFor(payload, timeframe) {
  const backendRole = payload?.decision_synthesis?.timeframe_role || {};
  const fallback = fallbackTimeframeRoles[timeframe] || {
    role: "ROLE_UNAVAILABLE",
    tactical: tacticalTimeframes.includes(timeframe),
    rawProbabilityHidden: regimeTimeframes.includes(timeframe),
  };
  return {
    role: backendText(backendRole.role) || fallback.role,
    tactical:
      typeof backendRole.tactical === "boolean" ? backendRole.tactical : fallback.tactical,
    rawProbabilityHidden:
      typeof backendRole.raw_probability_hidden_by_default === "boolean"
        ? backendRole.raw_probability_hidden_by_default
        : fallback.rawProbabilityHidden,
    plainEnglish:
      backendText(backendRole.plain_english) || "Backend timeframe role description unavailable.",
  };
}

function timeframeGroupFor(payload, timeframe) {
  return timeframeRoleFor(payload, timeframe).tactical ? "tactical" : "regime";
}

function displayRole(role) {
  return backendText(role)?.replaceAll("_", " ").toLowerCase() || "role unavailable";
}

function matrixBlockingItem(stack) {
  return shownChecks(stack).find((item) => item.status === "BLOCK") || null;
}

function matrixRawProbability(probability = {}) {
  return keyValueTable([
    ["Up", formatFractionPct(probability.p_up)],
    ["Down", formatFractionPct(probability.p_down)],
    ["In band", formatFractionPct(probability.p_timeout)],
  ]);
}

function matrixProbabilityBlock(probability = {}, role = {}) {
  const block = document.createElement("div");
  block.className = "matrix-probability";
  if (probability.informational_only === true) {
    block.classList.add("matrix-probability-muted");
    block.append(decisionBadge("Informational only", "warn"));
  }
  if (role.rawProbabilityHidden) {
    const advanced = document.createElement("details");
    advanced.className = "matrix-advanced-context";
    advanced.append(textBlock("summary", "Advanced (uncalibrated context)"));
    advanced.append(
      textBlock(
        "p",
        "Uncalibrated context. Treat these values as informational only.",
        "matrix-context-warning",
      ),
    );
    advanced.append(matrixRawProbability(probability));
    block.append(advanced);
  } else {
    block.append(matrixRawProbability(probability));
  }
  if (backendText(probability.reliability_warning)) {
    block.append(textBlock("p", probability.reliability_warning, "matrix-reliability-note"));
  }
  return block;
}

function horizonCard(payload) {
  const node = document.createElement("article");
  const display = payload.frontend_display || {};
  const timeframe = payload.timeframes?.primary || "n/a";
  const synthesis = payload.decision_synthesis || {};
  const probability = synthesis.probability_interpretation || {};
  const quality = synthesis.model_quality_summary || {};
  const role = timeframeRoleFor(payload, timeframe);
  const blocking = matrixBlockingItem(synthesis.actionability_stack);
  const heatBand = getScoreHeatBand(display.total_score);
  const servedReference = payload.decision_brief?.probability_type === "DESCRIPTIVE_REFERENCE_6BAR_INSIDE_BAND_FREQUENCY";

  node.className = `result-card timeframe-card horizon-card note-frame ${
    role.tactical ? "tactical-horizon-card" : "regime-horizon-card"
  }`;
  node.dataset.timeframeCard = timeframe;
  const screen = payload.first_screen && firstScreenOf(payload);
  if (!servedReference && !screen) {
    node.style.setProperty("--heat-main", heatBand.mainColor);
    node.style.setProperty("--heat-border", heatBand.mainColor);
  }

  if (blocking && !screen) {
    const blockBanner = document.createElement("div");
    // The banner restates the gate result: its style is the gate view's kind, not a fixed red.
    const alert = gateAlertClass(gateViewOf(payload));
    blockBanner.className = `matrix-block-banner ${alert}`;
    blockBanner.append(decisionBadge("BLOCK", "block", alert));
    // With a view, the banner names the check that blocks, and the view below it carries the
    // gate summary with its framing: the summary is never shown apart from its framing.
    const viewLeads = Boolean(decisionViewOf(payload));
    blockBanner.append(
      textBlock(
        "span",
        (viewLeads ? null : backendText(blocking.plain_english)) ||
          backendText(blocking.label) ||
          "Blocked",
      ),
    );
    node.append(blockBanner);
  }

  const header = document.createElement("header");
  const headingGroup = document.createElement("div");
  if (!screen) headingGroup.append(textBlock("p", displayRole(role.role), "matrix-role"));
  headingGroup.append(textBlock("h2", timeframe));
  const coinName = textBlock("p", payload.normalized_symbol || payload.symbol, "muted");
  coinName.setAttribute("data-keep-text", "");
  headingGroup.append(coinName);
  const detailButton = document.createElement("button");
  detailButton.type = "button";
  detailButton.className = "detail-button ghost";
  detailButton.textContent = "Chi tiết";
  header.append(headingGroup, detailButton);
  node.append(header);
  if (screen) return fillFirstCard(node, payload, screen, role, heatBand);

  const view = decisionViewOf(payload);
  if (view) {
    // The one authoritative view leads (plan §14.1-§14.2): its state, its sentence, then its
    // rows. No raw probability is shown beside it.
    const headline = textBlock("p", view.headline, "decision-headline");
    headline.dataset.decisionState = view.state;
    node.append(headline);
    const referenceBrief = payload.decision_brief;
    if (servedReference && backendText(referenceBrief?.uncalibrated_banner)) {
      const referenceLabel = document.createElement("p");
      referenceLabel.className = "model-readiness";
      referenceLabel.textContent = referenceBrief.uncalibrated_banner;
      node.append(referenceLabel);
    }
    node.append(textBlock("p", view.detail, "decision-detail"));
    node.append(...gateFramingBlocks(gateViewOf(payload)));
    node.append(textBlock("p", role.plainEnglish, "matrix-role-description"));
    node.append(
      keyValueTable([
        ...decisionViewRows(payload, view),
        // The heat is a reading of the percentages: none is shown where the view assesses none.
        ...(notAssessedByView(payload) || payload.decision_brief?.probability_type === "DESCRIPTIVE_REFERENCE_6BAR_INSIDE_BAND_FREQUENCY"
          ? []
          : [["Signal heat (not risk)", heatBand.level]]),
      ]),
    );
  } else {
    // A payload without a view (none is served today): its readings, and no older decision.
    node.append(textBlock("p", role.plainEnglish, "matrix-role-description"));
    node.append(
      keyValueTable([
        ["Interpretation", probability.interpretation_label],
        ["Directional edge", formatFractionPct(probability.directional_edge)],
        ["Reliability", quality.reliability_status],
      ]),
    );
    if (quality.not_win_rate === true) {
      node.append(textBlock("p", "Historical outcome-rate metric: Not established.", "muted"));
    }
    node.append(matrixProbabilityBlock(probability, role));
  }

  const demoBanner = textBlock("p", dataBannerFor(payload), "demo-banner");
  node.append(demoBanner);
  detailButton.addEventListener("click", () => openDetail(payload));
  node.addEventListener("click", (event) => {
    if (event.target.closest("button, details")) {
      return;
    }
    openDetail(payload);
  });
  return node;
}

function horizonGroupSection(group) {
  const wrapper = document.createElement("section");
  wrapper.className = `horizon-group horizon-group-${group.key}`;
  wrapper.dataset.horizonGroupSection = group.key;
  const header = document.createElement("div");
  header.className = "horizon-group-header";
  const heading = document.createElement("div");
  heading.append(textBlock("p", group.kicker, "eyebrow"));
  heading.append(textBlock("h2", group.title));
  heading.append(textBlock("p", group.description, "muted"));
  header.append(heading);
  const grid = document.createElement("div");
  grid.className = "timeframe-group-grid";
  grid.dataset.horizonGroup = group.key;
  for (const timeframe of group.timeframes) {
    grid.append(loadingCard(timeframe));
  }
  wrapper.append(header, grid);
  return wrapper;
}

function horizonGroups() {
  return [
    horizonGroupSection(
      {
        key: "tactical",
        kicker: "15m · 1H · 4H",
        title: "Tactical Horizon Matrix",
        description: "Backend timing and setup views.",
        timeframes: tacticalTimeframes,
      },
    ),
    horizonGroupSection(
      {
        key: "regime",
        kicker: "1D · 1W · 1M",
        title: "Regime Context",
        description: "Higher-horizon context, not an equal tactical forecast.",
        timeframes: regimeTimeframes,
      },
    ),
  ];
}

function appendDefinitionRows(dl, values) {
  for (const row of values) {
    const [label, value] = row;
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = label;
    if (row.receipt) dd.setAttribute("data-save-receipt", row.receipt);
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

function batchErrorMessage(item) {
  const errorItem = item && typeof item === "object" && !Array.isArray(item) ? item : null;
  const detail =
    errorItem?.detail &&
    typeof errorItem.detail === "object" &&
    !Array.isArray(errorItem.detail)
      ? errorItem.detail
      : null;
  const error =
    detail?.error && typeof detail.error === "object" && !Array.isArray(detail.error)
      ? detail.error
      : null;
  const message =
    typeof error?.message === "string" && error.message.trim()
      ? error.message.trim()
      : "Batch item could not be analyzed.";
  const code =
    typeof error?.code === "string" && error.code.trim() ? error.code.trim() : null;
  const symbol =
    typeof errorItem?.symbol === "string" && errorItem.symbol.trim()
      ? ` (${errorItem.symbol.trim()})`
      : "";
  const label =
    Number.isInteger(errorItem?.index) && errorItem.index >= 0
      ? `Item ${errorItem.index + 1}${symbol}`
      : `Batch item${symbol}`;
  const codeSuffix = code ? ` (Code: ${code})` : "";

  return `${label}: ${message}${codeSuffix}`;
}

function batchFailureMessage(status, payload) {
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
    return loginFailureMessage(status, payload);
  }
  if (status === 422) {
    return "Batch request was not accepted. Enter at least one symbol and try again.";
  }
  if (backendMessage) {
    return backendMessage;
  }
  if (typeof status !== "number") {
    return "Unable to reach the service. Check your connection and try again.";
  }
  return "Batch analysis is temporarily unavailable. Try again shortly.";
}

function renderBatchFailure(target, message) {
  const node = document.createElement("article");
  node.className = "result-card error-card note-frame";
  node.textContent = message;
  target.replaceChildren(node);
}

function renderResults(target, payloads, errors = [], items) {
  target.replaceChildren();
  if (Array.isArray(items)) {
    const payloadsByRunId = new Map(payloads.map((payload) => [payload.run_id, payload]));
    for (const item of items) {
      if (item.status === "OK") {
        const payload = payloadsByRunId.get(item.run_id);
        if (payload) target.append(overviewCard(payload));
      } else if (item.status === "ERROR") {
        const node = document.createElement("article");
        node.className = "result-card note-frame";
        node.textContent = batchErrorMessage(item);
        target.append(node);
      }
    }
    return;
  }
  for (const payload of payloads) {
    target.append(overviewCard(payload));
  }
  for (const item of errors) {
    const node = document.createElement("article");
    node.className = "result-card note-frame";
    node.textContent = batchErrorMessage(item);
    target.append(node);
  }
}

// The cells of a comparison row after the coin, in the order of the template's heads.
const COMPARISON_CELLS = [
  "compare-data",
  "compare-loss",
  "compare-check",
  "compare-saved",
  "compare-open",
];

// Several coins of one batch, one row each, in the order they were entered: never sorted, never
// ranked, and no colour or sign that depends on a figure. The heads and the note are index.html's
// (the template); what stands in a cell is the backend's, as the coin's card shows it. Null when
// there is nothing to compare: fewer than two coins, or an answer without its items.
function comparisonTable(items, payloads) {
  const template = document.querySelector("#compareTemplate")?.content?.firstElementChild;
  if (!Array.isArray(items) || items.length < 2 || !Array.isArray(payloads) || !template) {
    return null;
  }
  const block = template.cloneNode(true);
  const heads = [...block.querySelectorAll("th")].map((head) => head.textContent.trim());
  // As for the cards: an analysis is shown under its own run id and no other.
  const payloadsByRunId = new Map(payloads.map((payload) => [payload.run_id, payload]));
  const body = block.querySelector("tbody");
  let figures = 0;
  for (const item of items) {
    const payload =
      item.status === "OK" && item.run_id ? payloadsByRunId.get(item.run_id) : undefined;
    const row = payload ? comparisonRow(payload, heads) : comparisonRowWithout(item, heads);
    if (row.querySelector(".loss-figure")) figures += 1;
    body.append(row);
  }
  block.querySelector("caption").textContent = `${items.length} coin bạn vừa xem`;
  // What the loss figure means is said when a figure is shown, and only then.
  if (!figures) block.querySelector("[data-loss-note]").remove();
  return block;
}

function comparisonCell(label, className, content = ["–"], tagName = "td") {
  const cell = document.createElement(tagName);
  cell.setAttribute("data-label", label);
  if (className) cell.className = className;
  cell.append(...content);
  return cell;
}

function comparisonCoin(name, label) {
  const cell = comparisonCell(label, "compare-coin", [backendText(name) || "–"], "th");
  cell.setAttribute("scope", "row");
  cell.setAttribute("data-keep-text", "");
  return cell;
}

// An item without an analysis to show: the coin as it was entered, and what the batch said of it.
function comparisonRowWithout(item, heads) {
  const row = document.createElement("tr");
  row.className = "compare-row";
  row.append(comparisonCoin(item.symbol, heads[0]));
  if (item.status === "ERROR") {
    row.classList.add("compare-row-error");
    const message = comparisonCell(heads[1], "", [batchErrorMessage(item)]);
    message.setAttribute("colspan", String(heads.length - 1));
    row.append(message);
    return row;
  }
  row.append(...COMPARISON_CELLS.map((name, at) => comparisonCell(heads[at + 1], name)));
  return row;
}

function comparisonRow(payload, heads) {
  const screen = payload.first_screen && firstScreenOf(payload);
  const row = document.createElement("tr");
  row.className = "compare-row";
  const open = textBlock("button", "Chi tiết", "detail-button ghost");
  open.type = "button";
  open.addEventListener("click", () => openDetail(payload));
  let saved;
  const contents = [["Xem Chi tiết."], undefined, undefined, undefined, [open]];
  if (screen) {
    const { data, no_trade: trade } = screen;
    const checks = trade
      ? [
          textBlock("strong", trade.headline),
          ...trade.reason_lines.map((line) => textBlock("p", line)),
          textBlock("p", trade.framing, "muted"),
        ]
      : gateFramingBlocks(gateViewOf(payload));
    saved = cardStorageRow(payload);
    contents[0] = [textBlock("strong", data.word), ` ${data.text}`];
    contents[1] = comparisonLoss(payload);
    contents[2] = checks.length ? checks : undefined;
    contents[3] = [saved[1]];
  }
  const cells = COMPARISON_CELLS.map((name, at) =>
    comparisonCell(heads[at + 1], name, contents[at]),
  );
  if (saved) {
    // The card asks for this analysis's save receipt; its answer is written here as well.
    cells[3].setAttribute("data-save-receipt", "vi-table");
    cells[3].setAttribute("data-compare-run", payload.run_id);
  }
  row.append(comparisonCoin(payload.normalized_symbol || payload.symbol, heads[0]), ...cells);
  return row;
}

function comparisonLoss(payload) {
  const risk = payload.risk_line;
  if (!risk) return payload.timeframes?.primary === "4H" ? ["–"] : ["Chỉ có ở khung 4 giờ (4H)."];
  return risk.status === "AVAILABLE"
    ? [
        textBlock("strong", risk.display.figure, "loss-figure"),
        textBlock("p", risk.display.validation_line, "muted not-validated"),
      ]
    : [risk.display.line];
}

function replaceTimeframeCard(target, timeframe, node, groupKey) {
  // The card this timeframe showed is replaced: its receipt watch ends with it.
  cancelSaveReceipts(target, timeframe);
  const current = target.querySelector(`[data-timeframe-card="${timeframe}"]`);
  const group = target.querySelector(`[data-horizon-group="${groupKey}"]`);
  if (current && current.parentElement === group) {
    current.replaceWith(node);
    return;
  }
  current?.remove();
  if (!group) {
    target.append(node);
    return;
  }
  const order = groupKey === "tactical" ? tacticalTimeframes : regimeTimeframes;
  const position = order.indexOf(timeframe);
  const next = [...group.querySelectorAll("[data-timeframe-card]")].find(
    (item) => order.indexOf(item.dataset.timeframeCard) > position,
  );
  group.insertBefore(node, next || null);
}

function renderTimeframePlaceholders(target) {
  cancelSaveReceipts(target);
  target.replaceChildren(...horizonGroups());
  hideDetail();
}

// One coin in one timeframe: the only place that asks for a single analysis.
function requestAnalysis(symbol, analysisMode, timeframe) {
  return sessionApi("/v1/analyze", {
    method: "POST",
    body: JSON.stringify({ symbol, analysis_mode: analysisMode, timeframe }),
  });
}

async function runTimeframeSet({ symbol, analysisMode, target, loadingSelector, payloadStore }) {
  payloadStore.clear();
  renderTimeframePlaceholders(target);
  setLoading(loadingSelector, true);
  setAnalysisActive(true);
  try {
    const requests = singleTimeframes.map(async (timeframe) => {
      try {
        const payload = await requestAnalysis(symbol, analysisMode, timeframe);
        payloadStore.set(timeframe, payload);
        payloadStore.set(payload.run_id, payload);
        if (target === singleResult) tabsToRepeat.add("single");
        const card = horizonCard(payload);
        replaceTimeframeCard(target, timeframe, card, timeframeGroupFor(payload, timeframe));
        watchSaveReceipt(target, timeframe, payload, card);
      } catch (error) {
        replaceTimeframeCard(
          target,
          timeframe,
          errorCard(timeframe, error),
          tacticalTimeframes.includes(timeframe) ? "tactical" : "regime",
        );
      }
    });
    await Promise.allSettled(requests);
    markRefreshed();
  } finally {
    setAnalysisActive(false);
    setLoading(loadingSelector, false);
  }
}

async function runSingleAnalysis(form) {
  await runTimeframeSet({
    symbol: String(form.get("symbol") || "").trim(),
    analysisMode: form.get("analysis_mode"),
    target: singleResult,
    loadingSelector: "#singleLoading",
    payloadStore: singlePayloads,
  });
}

async function openDetail(payload) {
  let detailView = null;
  if (payload.run_id && payload.frontend_display?.detail_available !== false) {
    try {
      detailView = await sessionApi(`/v1/analyze/detail/${payload.run_id}`);
    } catch {
      detailView = null;
    }
  }
  if (!detailView && payload.detail_view && Object.keys(payload.detail_view).length > 0) {
    detailView = payload.detail_view;
  }
  // Whatever the panel showed is replaced now: its receipt watch ends with it.
  cancelSaveReceipts(detailPanel);
  if (!detailView) {
    renderDetailUnavailable(payload);
    return;
  }
  renderStructuredDetail(payload, detailView);
  detailPanel.scrollIntoView({ behavior: "smooth", block: "start" });
}

function formatRecentTime(value) {
  // `new Date(null)` is the epoch, not an invalid date, so a null never reaches the formatter.
  const parts = value == null ? null : vietnamTimeParts(value);
  return parts ? formatVietnamTime(value) : String(value || "Time unavailable");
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
  if (run.is_live_data === true) {
    parts.push("Live data");
  } else if (run.is_live_data === false) {
    parts.push("Not live data");
  }
  return parts.join(" · ");
}

function recentEmptyMessage(totalCount, sourceNote) {
  return totalCount === 0
    ? `No recent analyses yet.${sourceNote}`
    : `No recent analyses match the selected filters.${sourceNote}`;
}

// `names`: the values are coin names, which are never translated.
function setRecentFilterOptions(select, values, allLabel, names = false) {
  const selected = select.value;
  select.replaceChildren();
  const all = document.createElement("option");
  all.value = "";
  all.textContent = allLabel;
  select.append(all);
  for (const value of values) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = value;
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
    true,
  );
  setRecentFilterOptions(
    document.querySelector("#recentTimeframeFilter"),
    uniqueRecentValues(runs, "primary_timeframe", singleTimeframes),
    "All timeframes",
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

function renderRecentRuns(runs, source) {
  const target = document.querySelector("#recentList");
  const status = document.querySelector("#recentStatus");
  target.replaceChildren();
  const sourceNote = source === "in_process" ? " History is not durable right now." : "";
  if (runs.length === 0) {
    status.textContent = recentEmptyMessage(recentRuns.length, sourceNote);
    return;
  }
  status.textContent = `${runs.length} recent ${runs.length === 1 ? "analysis" : "analyses"}.${sourceNote}`;
  for (const run of runs) {
    const row = document.createElement(run.detail_available ? "button" : "div");
    const symbol = document.createElement("strong");
    const mode = document.createElement("span");
    const timeframe = document.createElement("span");
    const sourceIndicator = document.createElement("span");
    const time = document.createElement("time");
    row.className = "recent-row";
    symbol.textContent = run.symbol || "Symbol unavailable";
    if (run.symbol) symbol.setAttribute("data-keep-text", "");
    mode.textContent = run.analysis_mode || "Mode unavailable";
    if (run.primary_timeframe != null) {
      timeframe.textContent = run.primary_timeframe;
    }
    sourceIndicator.textContent = recentSourceLabel(run);
    time.dateTime = run.as_of_utc || "";
    time.textContent = formatRecentTime(run.as_of_utc);
    row.append(symbol, mode);
    if (run.primary_timeframe != null) {
      row.append(timeframe);
    }
    if (sourceIndicator.textContent) {
      row.append(sourceIndicator);
    }
    row.append(time);
    if (run.detail_available) {
      row.type = "button";
      row.addEventListener("click", () => openDetail(run));
    } else {
      row.classList.add("recent-row-disabled");
      const note = document.createElement("small");
      note.textContent = "Full breakdown not available after restart.";
      row.append(note);
    }
    target.append(row);
  }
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

function hideDetail() {
  cancelSaveReceipts(detailPanel);
  detailPanel.replaceChildren();
  detailPanel.classList.add("hidden");
}

function renderDetailUnavailable(payload) {
  const message = document.createElement("p");
  message.className = "muted";
  message.textContent = "Detail Analysis is unavailable for this result.";
  const unavailable = section("Detail Analysis", [
    keyValueTable([
      ["Symbol", payload?.normalized_symbol],
      ["Run ID", payload?.run_id],
      ["Status", "Unavailable"],
    ]),
    message,
  ]);
  unavailable.classList.add("note-frame");
  detailPanel.replaceChildren(unavailable);
  detailPanel.classList.remove("hidden");
  detailPanel.scrollIntoView({ behavior: "smooth", block: "start" });
}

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
  button.className = "download-json-button ghost";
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
// and it never puts up the card's BLOCK banner by itself.
const RETIRED_CHECKS = ["final_decision"];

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

function renderProbabilityInterpretation(probability = {}, timeframeRole = {}, payload = {}) {
  // Under an accepted claim the view's detail states what the percentages carry, in place of
  // the heuristic reading, its "informational only" badge and its reliability warning.
  const accepted = acceptedViewOf(payload);
  const card = document.createElement("article");
  card.className = "decision-context-card probability-interpretation";
  if (probability.informational_only === true && !accepted) {
    card.classList.add("probability-informational");
  }
  const heading = document.createElement("div");
  heading.className = "decision-context-heading";
  heading.append(textBlock("h4", "Probability interpretation"));
  if (probability.informational_only === true && !accepted) {
    heading.append(decisionBadge("Informational only", "warn"));
  }
  card.append(heading);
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

  const rawValues = keyValueTable(legacyProbabilityRows(payload, probabilityValues(probability)));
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
  return `${(value * 100).toFixed(1)}%`;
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
function renderDecisionViewSection(payload, view) {
  const gates = gateViewOf(payload);
  const referenceDisplay =
    payload.reference_state?.display || payload.detail_view?.reference_state?.display;
  const referenceBlock = renderReferenceDisplay(referenceDisplay);
  return section("Decision view", [
    textBlock("p", view.headline, "decision-headline"),
    textBlock("p", view.detail, "decision-detail"),
    ...gateFramingBlocks(gates),
    ...gateDetailList(gates),
    keyValueTable(decisionViewRows(payload, view)),
    textBlock("p", view.range?.meaning || "", "muted"),
    // What the percentages are: the backend's sentence, where the view carries one.
    ...(backendText(view.range?.explanation)
      ? [textBlock("p", view.range.explanation, "muted")]
      : []),
    ...(referenceBlock ? [referenceBlock] : []),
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

function firstScreenBlock(payload, screen) {
  const block = document.createElement("div");
  block.className = "first-screen";
  block.lang = "vi";
  const { data, no_trade: trade } = screen;
  const quality = textBlock("p", data.label + " ", "first-data");
  quality.append(textBlock("strong", data.word, "tone-" + data.tone), " " + data.text);
  block.append(quality);
  if (payload.risk_line) block.append(renderRiskLine(payload.risk_line, true));
  if (trade) {
    const reasons = document.createElement("div");
    reasons.className = "first-no-trade";
    reasons.append(
      textBlock("strong", trade.headline),
      ...trade.reason_lines.map((line) => textBlock("p", line)),
      textBlock("p", trade.framing, "muted"),
    );
    block.append(reasons);
  } else {
    block.append(...gateFramingBlocks(gateViewOf(payload)));
  }
  return block;
}

function cardStorageRow(payload) {
  const status = payload.debug?.persistence_status ||
    payload.detail_view?.debug_lite?.persistence_status;
  let value = persistenceStatusText(status);
  if (status === "OK") value = CARD_RECEIPT_TEXT.PENDING;
  if (status === "UNAVAILABLE") value = CARD_RECEIPT_TEXT.FAILED;
  if (status === "STATELESS") value = CARD_RECEIPT_TEXT.NOT_RETAINED;
  const row = ["Lưu kết quả:", value];
  row.receipt = "vi";
  return row;
}

function fillFirstCard(node, payload, screen, role, heatBand) {
  node.classList.add("first-card");
  const view = decisionViewOf(payload);
  const block = firstScreenBlock(payload, screen);
  const served = payload.reference_state?.status === "SERVED";
  if (served) {
    const label = payload.decision_brief?.uncalibrated_banner;
    if (backendText(label)) block.append(textBlock("p", label, "model-readiness"));
    block.append(keyValueTable(decisionViewRows(payload, view, "reference")));
  }
  block.append(keyValueTable([cardStorageRow(payload)]));
  const more = document.createElement("details");
  const rows = decisionViewRows(payload, view, "other");
  if (!served && !notAssessedByView(payload)) rows.push(["Signal heat (not risk)", heatBand.level]);
  const news = payload.analysis_mode === "METRICS_ONLY"
    ? "News disabled in METRICS_ONLY."
    : payload.news_addon_state?.status;
  more.append(
    textBlock("summary", "Thông tin khác (giờ, chi phí, bằng chứng)"),
    keyValueTable(rows),
    textBlock("p", displayRole(role.role), "matrix-role"),
    textBlock("p", role.plainEnglish, "matrix-role-description"),
    textBlock("p", view.headline, "decision-headline"),
    textBlock("p", dataBannerFor(payload), "demo-banner"),
    textBlock("p", news, "news-note"),
  );
  block.append(more);
  node.append(block);
  node.querySelector(".detail-button").addEventListener("click", () => openDetail(payload));
  node.addEventListener("click", (event) => {
    if (!event.target.closest("button, details")) openDetail(payload);
  });
  return node;
}

function firstDetailSections(payload, screen) {
  const symbol = payload.normalized_symbol || payload.symbol;
  const timeframe = payload.timeframes?.primary || payload.decision_view.time?.timeframe;
  // What a served analysis's percentages are is said here too, not only inside the closed fold.
  const reference =
    payload.reference_state?.status === "SERVED"
      ? renderReferenceDisplay(payload.reference_state.display)
      : null;
  const top = section(`${symbol} · ${timeframe}`, [
    firstScreenBlock(payload, screen),
    ...(reference ? [reference] : []),
  ]);
  const old = screen.old_chances;
  if (!old) return [top];
  const chances = section(old.title, [
    keyValueTable(old.rows),
    textBlock("strong", old.headline),
    ...old.lines.map((line) => textBlock("p", line)),
    textBlock("p", old.source_line, "muted"),
    textBlock("p", old.disclaimer, "muted"),
  ]);
  chances.lang = "vi";
  chances.classList.add("old-chances");
  return [top, chances];
}

function renderRiskLine(riskLine, first = false) {
  if (
    !riskLine ||
    typeof riskLine !== "object" ||
    Array.isArray(riskLine) ||
    riskLine.schema !== "risk-line.v1"
  ) return null;
  const display = riskLine.display;
  if (
    typeof display?.title !== "string" || !display.title.trim() ||
    typeof display.line !== "string" || !display.line.trim()
  ) return null;

  const lines = [];
  if (first && riskLine.status === "AVAILABLE") {
    lines.push(textBlock("strong", display.figure, "loss-figure"));
  }
  lines.push(textBlock("p", display.line));
  for (const text of [display.caveat_line, display.honesty_line]) {
    if (typeof text === "string" && text.trim()) lines.push(textBlock("p", text, "muted"));
  }
  if (typeof display.validation_line === "string" && display.validation_line.trim()) {
    lines.push(textBlock("p", display.validation_line, "muted not-validated"));
  }
  if (!first) return section(display.title, lines);
  const loss = document.createElement("div");
  loss.className = "first-loss";
  loss.append(textBlock("strong", display.title), ...lines);
  return loss;
}

// The detail panel opens on its plain sections (`lead`): the first screen, or a reopened run's own
// block. Every other section goes behind one closed fold, the same sections in the same order. A
// panel that has neither is left as it is: it never opens on a closed fold alone.
function foldTechnicalSections(lead) {
  if (!lead.length) return;
  for (const item of lead) item.classList.add("note-frame");
  const fold = document.createElement("details");
  fold.className = "technical-details";
  fold.append(
    textBlock("summary", "Thông tin khác (kỹ thuật)"),
    ...[...detailPanel.children].filter((item) => !lead.includes(item)),
  );
  detailPanel.append(fold);
}

function renderStructuredDetail(payload, detailView) {
  // Raw JSON and Download JSON are the backend's response exactly as it was returned: nothing
  // the renderers need is ever added to it.
  const backendResponse = payload;
  // A saved run has no view; the backend built one from what the run stores when it was read
  // back, and the run's own block shows it.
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
  // (the score; the data-quality status, age and failures; the provider's status and reason)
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
  const decisionSection = view ? renderDecisionViewSection(payload, view) : null;
  // A reopened run leads with its own block instead.
  const savedSection = saved ? renderSavedRun(backendResponse, saved) : null;
  const checksSection = renderDecisionSynthesis(payload.decision_synthesis, payload);
  const screen = payload.first_screen && firstScreenOf(payload);
  const riskSection = !screen && payload.risk_line ? renderRiskLine(payload.risk_line) : null;
  const firstSections = screen ? firstDetailSections(payload, screen) : [];

  detailPanel.replaceChildren(
    ...firstSections,
    ...(decisionSection ? [decisionSection] : []),
    ...(savedSection ? [savedSection] : []),
    ...(checksSection ? [checksSection] : []),
    ...(riskSection ? [riskSection] : []),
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
        ["Score", display.total_score],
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
          // Storage's status when the analysis was requested. A live analysis's Storage row (the
          // decision view's) shows its save receipt, which can say otherwise: so this label says
          // which of the two it is.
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
  );
  foldTechnicalSections(savedSection ? [savedSection] : firstSections);
  detailPanel.classList.remove("hidden");
  if (decisionSection) {
    // A live analysis is shown: its Storage row is among the decision view's rows. (A reopened
    // run's block has no such row: it is read back from history, so nothing is asked.)
    watchSaveReceipt(detailPanel, "detail", payload, decisionSection);
  }
}

async function restoreSession() {
  if (!(await loadSystemStatus())) {
    return false;
  }
  sessionGeneration += 1;
  loginPanel.classList.add("hidden");
  clearOperatorData();
  workspace.classList.remove("hidden");
  decor.setMode("work");
  document.querySelector("#logoutButton").classList.remove("hidden");
  sessionStatus.textContent = "Ready";
  updateRefreshButton();
  showAddressCoins();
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
    sessionGeneration += 1;
    loginPanel.classList.add("hidden");
    clearOperatorData();
    workspace.classList.remove("hidden");
    decor.setMode("work");
    document.querySelector("#logoutButton").classList.remove("hidden");
    sessionStatus.textContent = "Ready";
    updateRefreshButton();
    showAddressCoins();
    await loadSystemStatus();
  } catch (error) {
    loginStatus.textContent = loginFailureMessage(error?.status, error?.payload);
  }
});

function clearOperatorData() {
  cancelAllSaveReceipts();
  clearOverview();
  hideDetail();
  singleResult.replaceChildren();
  renderTimeframePlaceholders(singleResult);
  for (const selector of ["#batchResult", "#recentList", "#watchlistList", "#devResult"]) {
    document.querySelector(selector).replaceChildren();
  }
  document.querySelector("#recentStatus").textContent = "Recent analyses not loaded yet.";
  for (const selector of ["#recentSymbolFilter", "#recentTimeframeFilter", "#recentModeFilter"]) {
    document.querySelector(selector).value = "";
  }
  recentRuns = [];
  recentRunsSource = null;
  tabsToRepeat.clear();
  lastBatchRequest = null;
  currentWatchlistSymbol = null;
  calibrationDiagnosticsCache = null;
  calibrationDiagnosticsCachedAt = 0;
  calibrationDiagnosticsRequest = null;
}

function resetToLoggedOut() {
  loginPanel.classList.remove("hidden");
  workspace.classList.add("hidden");
  decor.setMode("login");
  document.querySelector("#logoutButton").classList.add("hidden");
  sessionStatus.textContent = "Locked";
  loginStatus.textContent = "";
  document.querySelector("#accessCode").value = "";
  clearOperatorData();
  analysisActive = false;
  refreshReadyAt = 0;
  lastRefreshed.textContent = "last refreshed: never";
  updatePersistenceStatus("UNKNOWN");
  updateDevModeUx({ enabled: false, configured: false });
  showPanel("batch");
  updateRefreshButton();
  // An analysis that still runs belongs to the session that ended: the next one may start its own.
  updateSubmitButtons();
}

function handleSessionExpired(generation) {
  if (generation !== sessionGeneration) return;
  if (workspace.classList.contains("hidden")) return;
  resetToLoggedOut();
  loginStatus.textContent = "Your session expired. Please sign in again.";
}

document.querySelector("#logoutButton").addEventListener("click", async () => {
  try {
    await api("/v1/auth/logout", { method: "POST" });
    resetToLoggedOut();
  } catch (error) {
    if (error?.status === 401) {
      resetToLoggedOut();
      return;
    }
    sessionStatus.textContent = "Log out failed — you are still signed in.";
  }
});

for (const button of document.querySelectorAll(".tab")) {
  button.addEventListener("click", () => showPanel(button.dataset.tab));
}

document.querySelector("#singleForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (analysisActive) return;
  await runSingleAnalysis(new FormData(event.currentTarget));
});

// The coins the next batch analyses, as chips a person can take away or add to. A pasted Radar
// message and the page's address only fill this list; nothing here asks for an analysis. It is
// mirrored in the form's `symbols` field, one per line, which is all the form sends.
const maxBatchCoins = 5;
let batchCoins = [];

// The coins written as STRK/USDT or STRK-USDT in a text, in upper case, in order, each once. A name
// is 1 to 12 letters A-Z and digits, and never a piece of a longer word. (No look-behind in the
// expression: an older phone would refuse the whole script for one.)
function coinsFromRadarText(text) {
  const pairs =
    /(?:^|[^\p{L}\p{M}\p{N}_-])-*([A-Za-z0-9]{1,12})[/-][Uu][Ss][Dd][Tt](?![\p{L}\p{M}\p{N}_])/gu;
  const found = [...String(text ?? "").matchAll(pairs)].map((pair) => pair[1].toUpperCase());
  return [...new Set(found)];
}

// Radar lists stocks and gold in a table of their own, between these two: its heading, and the
// notes under it.
const radarTableHeading = "cổ phiếu và vàng";
const radarTableEnd = "lưu ý";

// The names of a Radar message: `coins`, and `others` (stocks and gold). What stands under the
// table's heading is `others`, line by line, up to the notes. A line that begins with a sign (📡,
// 📊, 🔸, ⚠), or that names no pair, ends the table too: from there on a name is a coin again, as in
// any message without a table, so a shape not known here gives coins. Only "Cổ phiếu: …" and
// "Vàng: …", the table's own words for a part that is empty, do not end it: the gold may still
// follow. A name in both places is a coin. Line breaks may have been lost on the way: the heading
// and the notes begin a line here wherever they stand.
function radarNames(text) {
  const coins = [];
  const others = [];
  let apart = false;
  const lines = String(text ?? "")
    .normalize("NFC")
    .replace(new RegExp(`${radarTableHeading}|${radarTableEnd}`, "giu"), "\n$&")
    .split(/\r\n|\r|\n/);
  for (const line of lines) {
    if (!line.trim()) continue;
    const begins = (words) => line.toLowerCase().startsWith(words);
    const names = coinsFromRadarText(line);
    if (begins(radarTableHeading)) apart = true;
    else if (begins(radarTableEnd) || /^\s*\p{So}/u.test(line)) apart = false;
    else if (!names.length && !/^\s*(?:cổ phiếu|vàng):/iu.test(line)) apart = false;
    (apart ? others : coins).push(...names);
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
  return (named.find((coins) => coins.length) || []).slice(0, maxBatchCoins);
}

// The coins an address named are brought up once: when the page behind the sign-in is shown.
let addressCoinsToShow = false;

function showAddressCoins() {
  if (!addressCoinsToShow || workspace.classList.contains("hidden")) return;
  addressCoinsToShow = false;
  bringCoinsUp();
}

function takeCoinsFromAddress(search, hash) {
  const coins = coinsFromAddress(search, hash);
  if (!coins.length) return;
  setBatchCoins(coins);
  addressCoinsToShow = true;
  // A second link opened while another tab is shown: the coins are on this one.
  if (!workspace.classList.contains("hidden") && activeTabName() !== "batch") showPanel("batch");
  showAddressCoins();
}

// Both parts again, as at the start: Back from `#coins=…` brings the coins of `?coins=…`.
window.addEventListener("hashchange", () =>
  takeCoinsFromAddress(window.location.search, window.location.hash),
);

function radarStatusText(text, coins, others = []) {
  if (!String(text ?? "").trim()) return "";
  if (!coins.length) {
    return others.length
      ? `Tin này không có coin, chỉ có ${others.length} mã cổ phiếu hoặc vàng. ` +
          "App không tự chọn mã nào."
      : "Không thấy coin nào trong tin này. App tìm chữ dạng STRK/USDT.";
  }
  const found =
    coins.length > maxBatchCoins
      ? `Tin có ${coins.length} coin. App chỉ lấy ${maxBatchCoins} coin đầu.`
      : `App tìm thấy ${coins.length} coin (nhiều nhất ${maxBatchCoins}).`;
  return others.length
    ? `${found} Tin còn có ${others.length} mã cổ phiếu hoặc vàng, app chưa chọn.`
    : found;
}

// The stocks and gold of the message in the box, offered under the list and never chosen by
// themselves: a press adds one while there is room. One that is in the list is not offered.
let radarOthers = [];
let radarOthersBlock = null;

function showRadarOthers() {
  radarOthersBlock?.remove();
  radarOthersBlock = null;
  const offered = radarOthers.filter((name) => !batchCoins.includes(name));
  if (!offered.length) return;
  const names = document.createElement("div");
  names.className = "coin-chips";
  names.append(...offered.map(radarOtherButton));
  radarOthersBlock = document.createElement("div");
  radarOthersBlock.append(
    textBlock("p", "Cổ phiếu và vàng trong tin, chưa chọn:", "muted"),
    names,
  );
  document.querySelector("#coinChips").after(radarOthersBlock);
}

function radarOtherButton(name, at) {
  const button = textBlock("button", name, "ghost");
  button.type = "button";
  button.disabled = batchCoins.length >= maxBatchCoins;
  button.setAttribute("data-keep-text", "");
  button.setAttribute("aria-label", `Thêm ${name}`);
  button.addEventListener("click", () => {
    if (batchCoins.length >= maxBatchCoins) return;
    setBatchCoins([...batchCoins, name]);
    // The button that was pressed is gone: a keyboard goes on from the next one, or the list.
    const left = radarOthersBlock?.querySelectorAll("button") ?? [];
    const next = left[Math.min(at, left.length - 1)];
    (next && !next.disabled ? next : document.querySelector("#coinChips")).focus();
  });
  return button;
}

function coinChip(coin) {
  const chip = document.createElement("li");
  chip.className = "coin-chip";
  chip.setAttribute("data-keep-text", "");
  const remove = textBlock("button", "×", "coin-remove");
  remove.type = "button";
  remove.setAttribute("aria-label", `Bỏ ${coin}`);
  remove.addEventListener("click", () => removeBatchCoin(coin));
  chip.append(textBlock("span", coin), remove);
  return chip;
}

function setBatchCoins(coins, note = "") {
  batchCoins = coins.slice(0, maxBatchCoins);
  const full = batchCoins.length === maxBatchCoins;
  document.querySelector("#coinChips").replaceChildren(...batchCoins.map(coinChip));
  document.querySelector("#coinInput").disabled = full;
  document.querySelector("#coinAddButton").disabled = full;
  document.querySelector("#coinNote").textContent = full ? `Đã đủ ${maxBatchCoins} coin.` : note;
  document.querySelector("#batchSymbols").value = batchCoins.join("\n");
  document.querySelector("#batchSubmit").textContent = batchCoins.length
    ? `Phân tích ${batchCoins.length} coin`
    : "Phân tích";
  showRadarOthers();
  updateSubmitButtons();
}

function removeBatchCoin(coin) {
  const at = batchCoins.indexOf(coin);
  setBatchCoins(batchCoins.filter((name) => name !== coin));
  // The button that was pressed is gone: a keyboard goes on from the next one, or from the list.
  const chips = document.querySelector("#coinChips");
  const left = chips.querySelectorAll(".coin-remove");
  (left[Math.min(at, left.length - 1)] || chips).focus();
}

// A paste, not typing. A phone's keyboard may put its clipboard in as one text of its own
// ("insertText"): a single input that brings a whole pair is no one's typing.
function isPaste(event) {
  if (event.inputType === "insertFromPaste") return true;
  return event.inputType === "insertText" && coinsFromRadarText(event.data).length > 0;
}

// On a phone the coins found stand below the box, behind the keyboard: it is closed and they are
// brought up under the header. On a computer they are seen already, and nothing moves.
function bringCoinsUp() {
  if (!pageLayout()?.phone) return;
  document.activeElement?.blur?.();
  bringIntoView("#coinChips");
}

document.querySelector("#radarText").addEventListener("input", (event) => {
  const text = event.currentTarget.value;
  const { coins, others } = radarNames(text);
  radarOthers = others;
  document.querySelector("#radarStatus").textContent = radarStatusText(text, coins, others);
  if (!coins.length) {
    showRadarOthers();
    return;
  }
  setBatchCoins(coins);
  if (isPaste(event)) bringCoinsUp();
});

// The add field is a form of its own, so Enter (a phone's Go key too) adds the coin and can never
// send the batch.
document.querySelector("#coinForm").addEventListener("submit", (event) => {
  event.preventDefault();
  const field = document.querySelector("#coinInput");
  if (!field.value.trim()) return;
  const coins = coinsFromNames(field.value);
  if (!coins.length) {
    setBatchCoins(batchCoins, "Tên coin chỉ gồm chữ không dấu và số, ví dụ STRK.");
    return;
  }
  field.value = "";
  setBatchCoins([...new Set([...batchCoins, ...coins])]);
});

function batchRequestFromForm(form) {
  const symbols = String(form.get("symbols"))
    .split(/\s+/)
    .map((item) => item.trim())
    .filter(Boolean)
    .slice(0, 5);
  return {
    symbols,
    analysisMode: form.get("analysis_mode"),
    timeframe: form.get("timeframe"),
  };
}

// Where the header ends, and whether the page is laid out as on a phone: in one column, with the
// tab bar at the bottom (on a computer it stands in the header). Null where nothing is laid out.
function pageLayout() {
  const topbar = document.querySelector(".topbar");
  if (typeof topbar.getBoundingClientRect !== "function") return null;
  const header = topbar.getBoundingClientRect().bottom;
  return { header, phone: document.querySelector(".tabs").getBoundingClientRect().top >= header };
}

// On a phone a batch's progress and its answer stand below the paste box, out of sight: what is new
// is brought up under the header. On a computer, where it stands beside the box, nothing moves as
// long as it begins in the upper half of the window; begun lower, it would show too little.
function bringIntoView(selector) {
  const layout = pageLayout();
  if (!layout) return;
  const element = document.querySelector(selector);
  const { top } = element.getBoundingClientRect();
  const low = layout.phone ? layout.header + 60 : (layout.header + window.innerHeight) / 2;
  if (top >= layout.header && top < low) return;
  const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
  element.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
}

async function runBatchAnalysis(batchRequest) {
  hideDetail();
  const target = document.querySelector("#batchResult");
  // The cards shown are about to be replaced, by results or by a failure.
  cancelSaveReceipts(target);
  if (!Array.isArray(batchRequest?.symbols) || batchRequest.symbols.length === 0) {
    renderBatchFailure(target, "Enter at least one symbol to run batch analysis.");
    bringIntoView("#batchResult");
    return;
  }
  setLoading("#batchLoading", true);
  bringIntoView("#batchLoading");
  setAnalysisActive(true);
  try {
    lastBatchRequest = batchRequest;
    const requests = batchRequest.symbols.map((symbol) => ({
      symbol,
      analysis_mode: batchRequest.analysisMode,
      timeframe: batchRequest.timeframe,
    }));
    const payload = await sessionApi("/v1/analyze_batch", {
      method: "POST",
      body: JSON.stringify({ requests }),
    });
    renderResults(target, payload.results, payload.errors, payload.items);
    const comparison = comparisonTable(payload.items, payload.results);
    if (comparison) target.insertBefore(comparison, target.firstElementChild);
    if (payload.results.length) tabsToRepeat.add("batch");
    watchSaveReceipts(target, payload.results);
    // Each result carries storage's status from when its own analysis began, in the order they
    // ran. The last one is the latest report, and the badge is storage's status when last asked.
    const reported = Array.isArray(payload.results) ? payload.results : [];
    updateStatusFromPayload(reported[reported.length - 1] || {});
    markRefreshed();
  } catch (error) {
    renderBatchFailure(target, batchFailureMessage(error?.status, error?.payload));
  } finally {
    setAnalysisActive(false);
    setLoading("#batchLoading", false);
    bringIntoView("#batchResult");
  }
}

document.querySelector("#batchForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (analysisActive) return;
  await runBatchAnalysis(batchRequestFromForm(new FormData(event.currentTarget)));
});

// ---- The overview: up to five coins, each in its six timeframes. Its data only. What draws it is
// not built yet: nothing on the page starts it, and nothing here writes to the page.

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
// all are settled. What is still open ninety seconds after the last answer of its run is UNKNOWN,
// and so is, at once, a save whose receipt cannot be had. An analysis asked for again after its
// run has ninety seconds of its own.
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

  async function ask(save) {
    try {
      const receipt = await requestSaveReceipt(save);
      return saveReceiptText(receipt, save.run_id) === null ? "UNKNOWN" : receipt.state;
    } catch {
      return "UNKNOWN";
    }
  }

  async function startWalk() {
    if (walk || stopped) return;
    const mine = { over: false, timer: null };
    walk = mine;
    for (let save = saves.find(isOpen); save; save = saves.find(isOpen)) {
      const state = await ask(save);
      if (mine.over) return;
      if (state === "PENDING") {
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
        const save = { run, coin, run_id: payload.run_id, state, limited: false };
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
// - onTile(coin, timeframe, { tile }), or { failed: { message, code } };
// - onTile(coin, null, { refused }): no exchange knows the coin, which is one state of the coin;
// - onTile(coin, null, { saves }): how many of the coin's analyses are saved, pending, failed,
//   unknown, not_retained, whenever that changes (after the run has ended, too);
// - onTile(null, null, { waiting }): it has not started yet, because so many saves of the overview
//   before are not done. Thirty more would not fit beside them in the backend's queue.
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
  try {
    for (const coin of [...new Set(coins)].slice(0, maxBatchCoins)) {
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
// null, or why there is none: { message, code }.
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
    const code = error?.payload?.detail?.error?.code ?? null;
    return { message: error?.message || "Analysis failed.", code };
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
    no_trade: backendText(trade?.headline) ? trade.headline : null,
    reference_close_utc: view?.time?.reference_close_utc ?? null,
    risk_line: tileRiskLine(sent.risk_line),
    lamps: Object.fromEntries(
      Object.entries(TILE_LAMPS).map(([name, source]) => [name, lamp(source)]),
    ),
    skill_not_demonstrated: (blocks ?? []).some((one) => one.block === "SKILL_NOT_DEMONSTRATED"),
    system,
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
  return backendText(display?.line) ? { line: display.line } : null;
}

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

function appendWatchlistAnalysis(row, run) {
  const context = document.createElement("div");
  context.className = "watchlist-analysis-context";
  if (!run) {
    context.textContent = "No recent analysis found.";
    row.append(context);
    return;
  }

  const lastAnalyzed = document.createElement("time");
  lastAnalyzed.dateTime = run.as_of_utc || "";
  lastAnalyzed.textContent = `Last analyzed: ${formatRecentTime(run.as_of_utc)}`;
  context.append(lastAnalyzed);

  const timeframe = String(run.primary_timeframe || "").trim();
  if (timeframe) {
    const timeframeLabel = document.createElement("span");
    timeframeLabel.textContent = `Primary timeframe: ${timeframe}`;
    context.append(timeframeLabel);
  }

  const source = recentSourceLabel(run);
  if (source) {
    const sourceIndicator = document.createElement("span");
    sourceIndicator.textContent = source;
    context.append(sourceIndicator);
  }

  if (run.detail_available === true) {
    const openLatest = document.createElement("button");
    openLatest.type = "button";
    openLatest.className = "watchlist-open-latest ghost";
    openLatest.textContent = "Open latest analysis";
    openLatest.addEventListener("click", () => openDetail(run));
    context.append(openLatest);
  } else {
    const note = document.createElement("small");
    note.textContent = "Full breakdown not available after restart.";
    context.append(note);
  }
  row.append(context);
}

function renderWatchlist(symbols, status, runs = null) {
  const target = document.querySelector("#watchlistList");
  setWatchlistStatus(status);
  target.replaceChildren();
  if (!symbols.length) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "No symbols yet.";
    target.append(empty);
    return;
  }
  const latestBySymbol = Array.isArray(runs) ? latestRunsByNormalizedSymbol(runs) : null;
  for (const symbol of symbols) {
    const row = document.createElement("article");
    row.className = "watchlist-row";
    const symbolButton = document.createElement("button");
    symbolButton.type = "button";
    symbolButton.className = "watchlist-symbol";
    symbolButton.textContent = symbol;
    symbolButton.setAttribute("data-keep-text", "");
    symbolButton.addEventListener("click", () => openWatchlistSymbol(symbol));
    const removeButton = document.createElement("button");
    removeButton.type = "button";
    removeButton.className = "watchlist-remove ghost";
    removeButton.textContent = "Remove";
    removeButton.addEventListener("click", () => removeWatchlistSymbol(symbol));
    row.append(symbolButton, removeButton);
    if (latestBySymbol) {
      appendWatchlistAnalysis(row, latestBySymbol.get(symbol));
    }
    target.append(row);
  }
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

async function openWatchlistSymbol(symbol) {
  if (analysisActive) return;
  currentWatchlistSymbol = symbol;
  hideDetail();
  document.querySelector("#watchlistList").classList.add("hidden");
  document.querySelector("#watchlistView").classList.remove("hidden");
  document.querySelector("#watchlistSymbolTitle").textContent = `${symbol} Watchlist Symbol View`;
  await runTimeframeSet({
    symbol,
    analysisMode: document.querySelector("#watchlistMode").value,
    target: document.querySelector("#watchlistResult"),
    loadingSelector: "#watchlistLoading",
    payloadStore: watchlistPayloads,
  });
}

document.querySelector("#watchlistForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const symbol = String(new FormData(event.currentTarget).get("symbol") || "").trim();
  if (!symbol) {
    return;
  }
  await addWatchlistSymbol(symbol);
});

document.querySelector("#backToWatchlist").addEventListener("click", () => {
  hideDetail();
  document.querySelector("#watchlistView").classList.add("hidden");
  document.querySelector("#watchlistList").classList.remove("hidden");
});

async function refreshCurrentView() {
  if (analysisActive || Date.now() < refreshReadyAt) {
    updateRefreshButton();
    return;
  }
  const tab = activeTabName();
  if (tab === "single") {
    await runSingleAnalysis(new FormData(document.querySelector("#singleForm")));
    return;
  }
  if (tab === "watchlist") {
    if (!document.querySelector("#watchlistView").classList.contains("hidden") && currentWatchlistSymbol) {
      await openWatchlistSymbol(currentWatchlistSymbol);
    } else {
      await loadWatchlist();
      markRefreshed();
    }
    return;
  }
  if (tab === "batch") {
    const request = lastBatchRequest || batchRequestFromForm(new FormData(document.querySelector("#batchForm")));
    await runBatchAnalysis(request);
    return;
  }
  if (tab === "recent") {
    const reloaded = await loadRecentRuns();
    if (reloaded) {
      markRefreshed("history reloaded");
    } else {
      startRefreshCooldown();
    }
    return;
  }
  if (tab === "dev") {
    const refreshed = await loadSystemStatus();
    if (refreshed) {
      markRefreshed("status refreshed");
    } else {
      startRefreshCooldown();
    }
    return;
  }
  const refreshed = await loadSystemStatus();
  if (refreshed) {
    markRefreshed();
  } else {
    startRefreshCooldown();
  }
}

refreshButton.addEventListener("click", async () => {
  try {
    await refreshCurrentView();
  } catch (error) {
    sessionStatus.textContent = error.message || "Refresh failed";
  }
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
      button.className = "ghost";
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
// Trang trí: mưa mã, mưa tiền, thành phố đêm sáng đèn, núi vàng ở màn hình đăng nhập.
// Không đọc dữ liệu của app và không bao giờ phản ứng với kết quả của coin nào.
function createDecor(canvas) {
  const ctx = canvas && canvas.getContext ? canvas.getContext("2d") : null;
  const idle = { setMode() {}, setOn() {}, burst() {} };
  if (!ctx) return idle;

  const TAU = Math.PI * 2;
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
  const rnd = (a, b) => a + Math.random() * (b - a);
  let W = 0, H = 0, D = 1, mode = "login", on = true, raf = 0, last = 0;
  let front = null, items = [], sparks = [], code = null, codeCols = [], codeClock = 0, skyline = null, hoard = null;

  function sheet(w, h, draw) {
    const c = document.createElement("canvas");
    c.width = Math.max(1, Math.round(w));
    c.height = Math.max(1, Math.round(h));
    draw(c.getContext("2d"), c.width, c.height);
    return c;
  }

  function coinFace(marks) {
    return sheet(256, 256, (g) => {
      g.translate(128, 128);
      const face = g.createRadialGradient(-46, -54, 8, 0, 0, 126);
      face.addColorStop(0, "#fffbe6");
      face.addColorStop(0.32, "#fbdc83");
      face.addColorStop(0.72, "#dca437");
      face.addColorStop(1, "#8e5f12");
      g.fillStyle = "#65430a";
      g.beginPath(); g.arc(0, 0, 126, 0, TAU); g.fill();
      g.fillStyle = face;
      g.beginPath(); g.arc(0, 0, 121, 0, TAU); g.fill();
      g.fillStyle = "rgba(101,67,10,.55)";
      for (let i = 0; i < 52; i += 1) {
        g.beginPath();
        g.arc(Math.cos((i / 52) * TAU) * 110, Math.sin((i / 52) * TAU) * 110, 3.1, 0, TAU);
        g.fill();
      }
      g.lineWidth = 5; g.strokeStyle = "rgba(101,67,10,.85)";
      g.beginPath(); g.arc(0, 0, 99, 0, TAU); g.stroke();
      g.lineWidth = 2; g.strokeStyle = "rgba(255,251,230,.85)";
      g.beginPath(); g.arc(-1.5, -1.5, 96, 0, TAU); g.stroke();
      g.globalCompositeOperation = "destination-out";
      g.fillRect(-27, -27, 54, 54);
      g.globalCompositeOperation = "source-over";
      g.lineWidth = 8; g.strokeStyle = "#8a5c12"; g.strokeRect(-30, -30, 60, 60);
      g.lineWidth = 2; g.strokeStyle = "rgba(255,251,230,.9)"; g.strokeRect(-35, -35, 70, 70);
      if (marks) {
        g.textAlign = "center"; g.textBaseline = "middle";
        g.font = "700 46px ui-serif, Georgia, 'Times New Roman', serif";
        [["₿", 0, -65], ["Ξ", 66, 1], ["₮", 0, 68], ["₫", -66, 1]].forEach(([s, x, y]) => {
          g.fillStyle = "rgba(255,251,230,.8)"; g.fillText(s, x - 1.5, y - 1.5);
          g.fillStyle = "#5c3c08"; g.fillText(s, x, y);
        });
      } else {
        [[-64, -14, 34], [64, -26, 40]].forEach(([x, y, h]) => {
          g.strokeStyle = "#5c3c08"; g.lineWidth = 4;
          g.beginPath(); g.moveTo(x, y - 12); g.lineTo(x, y + h + 12); g.stroke();
          g.fillStyle = "#5c3c08"; g.fillRect(x - 9, y, 18, h);
        });
      }
    });
  }

  const coinA = coinFace(true);
  const coinB = coinFace(false);

  const note = sheet(300, 136, (g, w, h) => {
    const p = g.createLinearGradient(0, 0, w, h);
    p.addColorStop(0, "#f0f8e4"); p.addColorStop(0.5, "#c0e2bd"); p.addColorStop(1, "#8cc19e");
    g.fillStyle = p; g.fillRect(0, 0, w, h);
    g.save(); g.translate(w / 2, h / 2);
    g.strokeStyle = "rgba(20,84,62,.34)"; g.lineWidth = 1;
    for (let i = 0; i < 26; i += 1) {
      g.beginPath(); g.ellipse(0, 0, 92, 30, (i / 26) * Math.PI, 0, TAU); g.stroke();
    }
    g.restore();
    g.fillStyle = p; g.fillRect(0, 0, w, 13); g.fillRect(0, h - 13, w, 13);
    g.strokeStyle = "#1b5c45"; g.lineWidth = 4; g.strokeRect(8, 8, w - 16, h - 16);
    g.lineWidth = 1.3; g.strokeRect(14, 14, w - 28, h - 28);
    g.drawImage(coinA, w / 2 - 33, h / 2 - 33, 66, 66);
    g.fillStyle = "#134a37"; g.textAlign = "center"; g.textBaseline = "middle";
    g.font = "700 34px ui-serif, Georgia, 'Times New Roman', serif";
    g.fillText("68", 45, 42); g.fillText("68", w - 45, h - 41);
    g.font = "700 20px ui-serif, Georgia, serif";
    g.fillText("88", w - 40, 36); g.fillText("88", 40, h - 35);
  });

  const envelope = sheet(120, 172, (g, w, h) => {
    const p = g.createLinearGradient(0, 0, w, h);
    p.addColorStop(0, "#f2604b"); p.addColorStop(0.55, "#d32f20"); p.addColorStop(1, "#8f1711");
    g.fillStyle = p; g.beginPath(); g.roundRect(2, 2, w - 4, h - 4, 9); g.fill();
    g.strokeStyle = "#f7cf6d"; g.lineWidth = 3;
    g.beginPath(); g.roundRect(8, 8, w - 16, h - 16, 6); g.stroke();
    g.beginPath(); g.moveTo(9, 40); g.quadraticCurveTo(w / 2, 82, w - 9, 40); g.stroke();
    g.drawImage(coinA, w / 2 - 19, 42, 38, 38);
    g.fillStyle = "#fbdc83"; g.textAlign = "center"; g.textBaseline = "middle";
    g.font = "700 32px ui-serif, Georgia, 'Times New Roman', serif"; g.fillText("LỘC", w / 2, 122);
  });

  const ingot = sheet(190, 112, (g) => {
    const body = g.createLinearGradient(0, 20, 0, 108);
    body.addColorStop(0, "#fff0b8"); body.addColorStop(0.4, "#f3c14f"); body.addColorStop(1, "#8a5a10");
    g.fillStyle = "#6a450b"; g.beginPath(); g.ellipse(95, 44, 40, 28, 0, Math.PI, TAU); g.fill();
    const dome = g.createRadialGradient(80, 26, 4, 95, 46, 46);
    dome.addColorStop(0, "#fffbe6"); dome.addColorStop(0.5, "#f6cd62"); dome.addColorStop(1, "#b17a1d");
    g.fillStyle = dome; g.beginPath(); g.ellipse(95, 46, 36, 26, 0, Math.PI, TAU); g.fill();
    g.fillStyle = body; g.beginPath();
    g.moveTo(4, 26); g.quadraticCurveTo(95, 74, 186, 26);
    g.quadraticCurveTo(182, 74, 142, 104); g.lineTo(48, 104); g.quadraticCurveTo(8, 74, 4, 26);
    g.fill();
    g.strokeStyle = "rgba(255,251,230,.9)"; g.lineWidth = 3;
    g.beginPath(); g.moveTo(8, 29); g.quadraticCurveTo(95, 76, 182, 29); g.stroke();
  });

  const GLYPHS = "0101₿Ξ₮$₫%68888247";

  function make(first) {
    const p = Math.random();
    const kind = p < 0.6 ? "coin" : p < 0.86 ? "note" : p < 0.95 ? "envelope" : "ingot";
    const z = Math.pow(Math.random(), 1.5) * 0.9 + 0.42;
    const small = W < 640 ? 0.72 : 1;
    const base = kind === "coin" ? 25 : kind === "note" ? 40 : 34;
    return {
      kind, z, r: base * z * small, x: rnd(-20, W + 20), y: first ? rnd(-H * 0.2, H) : rnd(-160, -50),
      vy: rnd(34, 62) * (0.5 + z * 0.8), a: rnd(0, TAU), va: rnd(0.9, 2.4) * (Math.random() < 0.5 ? -1 : 1),
      t: rnd(-0.6, 0.6), vt: rnd(-0.35, 0.35), ph: rnd(0, TAU), sway: rnd(8, 30), back: Math.random() < 0.5,
    };
  }

  function wanted() {
    if (!on) return 0;
    const area = Math.min(1.5, (W * H) / 1100000);
    return Math.round((mode === "login" ? 46 : 24) * Math.max(0.42, area));
  }

  function drawCoin(g, r, a, back) {
    const c = Math.cos(a), w = Math.max(0.05, Math.abs(c)), s = Math.sin(a);
    const th = r * 0.17 * Math.abs(s) * (s * c < 0 ? -1 : 1);
    g.fillStyle = "#7c520f";
    g.beginPath(); g.ellipse(th, 0, r * w, r, 0, 0, TAU); g.fill();
    g.fillStyle = "#a87420";
    g.fillRect(Math.min(0, th), -r * 0.995, Math.abs(th), r * 1.99);
    g.drawImage(c > 0 === back ? coinB : coinA, -r * w, -r, 2 * r * w, 2 * r);
    if (w < 0.92) {
      g.fillStyle = `rgba(48,30,2,${(0.46 * (1 - w)).toFixed(3)})`;
      g.beginPath(); g.ellipse(0, 0, r * w, r, 0, 0, TAU); g.fill();
    }
  }

  function drawNote(g, r, a, ph) {
    const w = r * 2.7, h = r * 1.22, N = 30, turn = Math.cos(a * 0.55);
    const sy = Math.sign(turn || 1) * Math.max(0.12, Math.abs(turn));
    for (let i = 0; i < N; i += 1) {
      const u = i / N, bend = Math.sin(ph + u * 3.6), slope = Math.cos(ph + u * 3.6);
      const x = -w / 2 + u * w, y = bend * h * 0.2;
      g.drawImage(note, (i * 300) / N, 0, 300 / N, 136, x, y - (h / 2) * sy, w / N + 0.8, h * sy || 1);
      g.fillStyle = slope > 0 ? `rgba(255,255,255,${(slope * 0.16).toFixed(3)})` : `rgba(4,34,24,${(-slope * 0.38).toFixed(3)})`;
      g.fillRect(x, y - (h / 2) * Math.abs(sy), w / N + 0.7, h * Math.abs(sy));
    }
  }

  function drawItem(g, o) {
    g.save();
    g.translate(o.x + Math.sin(o.ph) * o.sway, o.y);
    g.globalAlpha = Math.min(1, 0.3 + o.z * 0.62) * (mode === "login" ? 1 : 0.86);
    if (o.kind === "coin") { g.rotate(o.t); drawCoin(g, o.r, o.a, o.back); }
    else if (o.kind === "note") { g.rotate(o.t * 0.8 + Math.sin(o.ph) * 0.22); drawNote(g, o.r, o.a, o.ph * 1.7); }
    else {
      const pic = o.kind === "envelope" ? envelope : ingot;
      const k = (o.r * 2) / Math.max(pic.width, pic.height), turn = o.kind === "envelope" ? Math.max(0.16, Math.abs(Math.cos(o.a * 0.6))) : 1;
      g.rotate(o.t + Math.sin(o.ph) * 0.18);
      g.drawImage(pic, (-pic.width * k * turn) / 2, (-pic.height * k) / 2, pic.width * k * turn, pic.height * k);
    }
    g.restore();
  }

  // A city at night, not a price chart: every tower stands on the ground and has lit windows, and the
  // roofs rise towards the middle from both sides, so no price and no trend can be read out of it.
  function buildSkyline() {
    let seed = 20261;
    const rand = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    const h = Math.min(420, H * 0.5), small = W < 640;
    return sheet(W * D, h * D, (g) => {
      g.scale(D, D);
      const glow = g.createRadialGradient(W / 2, h * 1.12, 10, W / 2, h * 1.12, Math.max(W * 0.62, 420));
      glow.addColorStop(0, "rgba(245,190,80,.34)"); glow.addColorStop(1, "rgba(245,190,80,0)");
      g.fillStyle = glow; g.fillRect(0, 0, W, h);

      const tower = (x, w, tall, near, spire) => {
        const top = h - tall;
        const wall = g.createLinearGradient(0, top, 0, h);
        wall.addColorStop(0, near ? "rgba(13,62,47,.98)" : "rgba(14,58,46,.62)");
        wall.addColorStop(1, near ? "rgba(6,30,23,.98)" : "rgba(8,34,27,.5)");
        g.fillStyle = wall; g.fillRect(x, top, w, tall);
        g.fillStyle = near ? "rgba(240,196,104,.5)" : "rgba(120,214,176,.26)";
        g.fillRect(x, top, w, 1.4); g.fillRect(x, top, 1, tall);
        if (spire) { g.fillRect(x + w / 2 - 0.8, top - spire, 1.6, spire); }
        if (!near) return;
        for (let wy = top + 8; wy < h - 6; wy += 9) {
          for (let wx = x + 5; wx < x + w - 5; wx += 7) {
            const lit = rand();
            if (lit < 0.42) { g.fillStyle = lit < 0.36 ? "rgba(255,214,128,.62)" : "rgba(96,240,184,.6)"; g.fillRect(wx, wy, 3, 4); }
          }
        }
      };
      const roof = (x) => 0.42 + 0.58 * Math.sin((Math.PI * (x + 1)) / (W + 2));
      [false, true].forEach((near) => {
        for (let x = near ? -8 : -20; x < W; ) {
          const w = (near ? 26 : 34) + rand() * (small ? 16 : 30);
          tower(x, w, h * roof(x + w / 2) * (near ? 0.2 + rand() * 0.3 : 0.38 + rand() * 0.28), near, !near && rand() < 0.3 ? 14 + rand() * 16 : 0);
          x += w + (near ? 3 + rand() * 12 : rand() * 9);
        }
      });
      // The tall one with its steps and spire: Landmark 81, in the middle of the picture.
      const base = small ? 11 : 17, foot = W * 0.55, tall = h * (small ? 0.62 : 0.74);
      [[3, 0.46], [2.1, 0.66], [1.3, 0.84], [0.62, 1]].forEach(([wide, part], i) => {
        tower(foot - (base * wide) / 2, base * wide, tall * part, true, i === 3 ? tall * 0.13 : 0);
      });
      const fade = g.createLinearGradient(0, 0, 0, h);
      fade.addColorStop(0, "rgba(0,0,0,0)"); fade.addColorStop(0.42, "rgba(0,0,0,.9)"); fade.addColorStop(1, "rgba(0,0,0,1)");
      g.globalCompositeOperation = "destination-in"; g.fillStyle = fade; g.fillRect(0, 0, W, h);
    });
  }

  function buildHoard() {
    const wide = W < 640 ? W * 0.5 : Math.min(470, W * 0.36), high = W < 640 ? 118 : 215;
    return sheet(W * D, (high + 60) * D, (g) => {
      g.scale(D, D);
      [0, 1].forEach((side) => {
        const pile = [];
        const count = W < 640 ? 90 : 210;
        for (let i = 0; i < count; i += 1) {
          const u = Math.pow(Math.random(), 1.35);
          const roof = high * Math.pow(1 - u, 1.45);
          pile.push({ x: u * wide * 1.08, y: high + 52 - Math.random() * roof, r: rnd(13, 23) * (W < 640 ? 0.8 : 1) });
        }
        pile.sort((p, q) => p.y - q.y).forEach((p, i) => {
          g.save();
          g.translate(side ? W - p.x + 8 : p.x - 8, p.y);
          if (i % 37 === 20) { g.rotate(rnd(-0.3, 0.3)); g.drawImage(ingot, -34, -24, 68, 40); }
          else { g.rotate(Math.PI / 2 + rnd(-0.45, 0.45)); drawCoin(g, p.r, rnd(0.55, 1.18), i % 3 === 0); }
          g.restore();
        });
      });
    });
  }

  function stepCode() {
    const g = code.getContext("2d");
    g.globalCompositeOperation = "destination-out";
    g.fillStyle = "rgba(0,0,0,.1)"; g.fillRect(0, 0, code.width, code.height);
    g.globalCompositeOperation = "source-over";
    g.font = "600 13px ui-monospace, Menlo, Consolas, monospace"; g.textAlign = "center";
    codeCols.forEach((c) => {
      const ch = GLYPHS[(Math.random() * GLYPHS.length) | 0];
      g.fillStyle = c.gold ? "rgba(250,214,130,.95)" : "rgba(70,236,172,.85)";
      g.fillText(ch, c.x, c.y);
      c.y += 17;
      if (c.y > code.height + 40) { c.y = rnd(-240, 0); c.gold = Math.random() < 0.16; }
    });
  }

  function resize() {
    W = window.innerWidth; H = window.innerHeight;
    D = Math.min(window.devicePixelRatio || 1, W < 640 ? 2 : 1.6);
    canvas.width = Math.round(W * D); canvas.height = Math.round(H * D);
    sparks = [];
    code = sheet(W, H, () => {});
    codeCols = [];
    for (let x = 11; x < W; x += W < 640 ? 26 : 32) codeCols.push({ x, y: rnd(-H, H), gold: Math.random() < 0.16 });
    for (let i = 0; i < 26; i += 1) stepCode();
    skyline = buildSkyline(); hoard = buildHoard();
    items = Array.from({ length: wanted() }, () => make(true));
    paint();
  }

  function paint() {
    ctx.setTransform(D, 0, 0, D, 0, 0);
    ctx.clearRect(0, 0, W, H);
    ctx.globalAlpha = mode === "login" ? 0.42 : 0.24;
    ctx.drawImage(code, 0, 0);
    ctx.globalAlpha = mode === "login" ? 0.95 : 0.6;
    ctx.drawImage(skyline, 0, H - skyline.height / D, W, skyline.height / D);
    ctx.globalAlpha = 1;
    const far = items.filter((o) => o.z < 0.8), near = items.filter((o) => o.z >= 0.8);
    far.forEach((o) => drawItem(ctx, o));
    if (on && (mode === "login" || W >= 1180)) {
      ctx.globalAlpha = mode === "login" ? 1 : 0.72;
      ctx.drawImage(hoard, 0, H - hoard.height / D + 6, W, hoard.height / D);
      ctx.globalAlpha = 1;
    }
    near.forEach((o) => drawItem(ctx, o));
    paintFront();
  }

  // Tiền tung khi bấm đồng xu: một lớp riêng ở phía trước, chỉ tồn tại trong lúc tung.
  function paintFront() {
    if (!sparks.length) { if (front) { front.remove(); front = null; } return; }
    if (!front) {
      front = document.createElement("canvas");
      front.className = "decor-front";
      front.setAttribute("aria-hidden", "true");
      front.width = canvas.width; front.height = canvas.height;
      document.body.append(front);
    }
    const g = front.getContext("2d");
    g.setTransform(D, 0, 0, D, 0, 0); g.clearRect(0, 0, W, H);
    sparks.forEach((o) => drawItem(g, o));
  }

  function step(dt) {
    codeClock += dt;
    if (codeClock > 0.11) { codeClock = 0; stepCode(); }
    const want = wanted();
    while (items.length < want) items.push(make(false));
    items.forEach((o) => {
      o.y += o.vy * dt; o.a += o.va * dt; o.t += o.vt * dt; o.ph += dt * 1.15;
      if (o.y > H + 90) Object.assign(o, make(false));
    });
    if (items.length > want) items.length = want;
    sparks = sparks.filter((o) => {
      o.vy += 820 * dt; o.x += o.vx * dt; o.y += o.vy * dt; o.a += o.va * dt; o.t += o.vt * dt;
      return o.y < H + 60;
    });
  }

  function frame(t) {
    raf = window.requestAnimationFrame(frame);
    if (t - last < 32) return;
    const dt = Math.min(0.06, (t - last) / 1000 || 0.033);
    last = t; step(dt); paint();
  }

  function run() {
    window.cancelAnimationFrame(raf); raf = 0;
    if (document.hidden) return;
    if (calm.matches || (!on && !sparks.length)) { if (items.length !== wanted()) items = Array.from({ length: wanted() }, () => make(true)); paint(); return; }
    raf = window.requestAnimationFrame(frame);
  }

  let timer = 0;
  window.addEventListener("resize", () => { window.clearTimeout(timer); timer = window.setTimeout(() => { resize(); run(); }, 160); });
  document.addEventListener("visibilitychange", run);
  calm.addEventListener?.("change", run);
  resize(); run();

  return {
    setMode(next) { mode = next === "login" ? "login" : "work"; if (items.length > wanted()) items.length = wanted(); paint(); run(); },
    setOn(next) { on = Boolean(next); run(); },
    burst(x, y) {
      if (calm.matches || !on) return;
      if (sparks.length > 90) return;
      for (let i = 0; i < 34; i += 1) {
        const o = make(true);
        const up = rnd(-0.95, 0.95);
        sparks.push(Object.assign(o, { kind: i % 5 === 0 ? "ingot" : "coin", x, y, sway: 0, r: rnd(11, 21), z: 1.1, vx: up * 420, vy: rnd(-620, -260), va: rnd(4, 9), vt: rnd(-2, 2) }));
      }
      run();
    },
  };
}
// DECOR-END

// The decoration stands behind the panels and knows nothing of the app: it is told whether the
// sign-in is open, whether it may rain, and where the header's coin was tapped. Nothing that shows
// an analysis, a receipt, an error or a figure may call it. A browser that cannot draw it gets the
// page without it.
let decor = { setMode() {}, setOn() {}, burst() {} };
try {
  decor = createDecor(document.querySelector("#decor"));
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
  const coin = document.querySelector("#brand .mark").getBoundingClientRect();
  decor.burst(coin.left + coin.width / 2, coin.top + coin.height / 2);
});

setMoneyRain(moneyRainWanted());
watchVietnamese();
setBatchCoins([]);
takeCoinsFromAddress(window.location.search, window.location.hash);
renderTimeframePlaceholders(singleResult);
void loadBuildFingerprint();
updatePersistenceStatus("UNKNOWN");
updateDevModeUx({ enabled: false, configured: false });
updateRefreshButton();
void restoreSession();
