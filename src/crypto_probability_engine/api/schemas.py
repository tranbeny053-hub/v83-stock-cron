"""Pydantic models for the stable API response contract."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from math import isclose
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from crypto_probability_engine.utils.invariants import validate_probability_state
from crypto_probability_engine.utils.validation import (
    ensure_json_sentinel_rules,
    ensure_utc_datetime,
)


class AnalysisMode(StrEnum):
    METRICS_ONLY = "METRICS_ONLY"
    NEWS_ADDON = "NEWS_ADDON"


class AssetClass(StrEnum):
    CRYPTO_SPOT = "CRYPTO_SPOT"
    CRYPTO_PERP = "CRYPTO_PERP"


class ErrorCode(StrEnum):
    INVALID_SYMBOL = "INVALID_SYMBOL"
    UNSUPPORTED_ASSET_CLASS = "UNSUPPORTED_ASSET_CLASS"
    PROVIDER_DEGRADED = "PROVIDER_DEGRADED"
    DATA_CONFLICT = "DATA_CONFLICT"
    STALE_CANDLES = "STALE_CANDLES"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    QUANT_COMPUTE_FAILED = "QUANT_COMPUTE_FAILED"
    EPISTEMIC_VOID = "EPISTEMIC_VOID"
    EXCHANGE_HEALTH_BLOCK = "EXCHANGE_HEALTH_BLOCK"
    SHELTER_MODE_BLOCK = "SHELTER_MODE_BLOCK"
    SCHEMA_VALIDATION_FAILED = "SCHEMA_VALIDATION_FAILED"
    BACKEND_TIMEOUT = "BACKEND_TIMEOUT"
    BATCH_LIMIT_EXCEEDED = "BATCH_LIMIT_EXCEEDED"
    RUN_NOT_FOUND = "RUN_NOT_FOUND"
    UNAUTHORIZED = "UNAUTHORIZED"
    REQUEST_TOO_LARGE = "REQUEST_TOO_LARGE"
    CROSS_SITE_REFUSED = "CROSS_SITE_REFUSED"


JsonObject = dict[str, Any]
# A moment in UTC to the second, written as the page reads it: "2026-12-29T04:00:00Z".
UtcSecond = Annotated[
    str,
    Field(
        pattern=(
            r"^[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])"
            r"T([01][0-9]|2[0-3])(:[0-5][0-9]){2}Z$"
        )
    ),
]


class ErrorEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ErrorCode
    message: str
    retry_after_seconds: int | None = None
    run_id: str | None = None
    provider_state_snapshot: JsonObject = Field(default_factory=dict)
    system_status_snapshot: JsonObject = Field(default_factory=dict)


class BuildInfoResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["build-info.v1"]
    release_id: str = Field(min_length=1, pattern=r"^UCPE-[A-Z0-9-]{3,}$")
    release_label: str = Field(min_length=1)
    environment: str = Field(min_length=1)
    source_milestone: str = Field(min_length=1)
    fingerprint: str = Field(min_length=1)


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str
    analysis_mode: AnalysisMode = AnalysisMode.METRICS_ONLY
    timeframe: str = "4H"
    asset_class: AssetClass = AssetClass.CRYPTO_SPOT
    include_detail: bool = True


class BatchAnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requests: list[AnalysisRequest] = Field(min_length=1, max_length=5)


class WatchlistRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str


CalibrationTimeframe = Literal["15m", "1H", "4H", "1D", "1W", "1M"]


class CalibrationReliabilityBucket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bucket: str
    bucket_count: int = Field(ge=0)
    avg_predicted_max_prob: float | None = None
    empirical_hit_rate: float | None = None
    calibration_gap: float | None = None
    bucket_sample_status: str


class CalibrationTimeframeItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timeframe: CalibrationTimeframe
    sample_count: int = Field(ge=0)
    valid_count: int = Field(ge=0)
    sample_gate: str
    reliability_status: str
    metrics_available: bool
    brier_score: float | None = None
    log_loss: float | None = None
    top_label_hit_rate: float | None = None
    reliability_buckets: list[CalibrationReliabilityBucket] | None = None
    outcome_distribution: dict[str, int] = Field(default_factory=dict)
    version_mix_warning: bool
    versions_present: dict[str, list[str]] = Field(default_factory=dict)
    warning: str


class CalibrationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["OK", "UNAVAILABLE"]
    repository: str
    generated_at: str
    source: Literal["CALIBRATION_SERVICE"] = "CALIBRATION_SERVICE"
    influence_mode: Literal["READ_ONLY_DIAGNOSTIC"] = "READ_ONLY_DIAGNOSTIC"
    not_win_rate: Literal[True] = True
    not_profitability_evidence: Literal[True] = True
    not_trade_ev: Literal[True] = True
    timeframes: list[CalibrationTimeframeItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error_class: str | None = None


class QuantV2Status(StrEnum):
    ACTIVE = "ACTIVE"
    DEGRADED = "DEGRADED"
    DISABLED = "DISABLED"


class QuantV2FeatureStatus(StrEnum):
    VALID = "VALID"
    INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
    STALE_INPUT = "STALE_INPUT"
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    COMPUTE_ERROR = "COMPUTE_ERROR"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    DEGRADED = "DEGRADED"


class QuantV2Family(StrEnum):
    VOLATILITY = "VOLATILITY"
    TREND = "TREND"
    VOLUME = "VOLUME"
    REGIME = "REGIME"


class QuantV2FeatureDataQuality(BaseModel):
    model_config = ConfigDict(extra="forbid")

    upstream_status: str | None
    provider_state_status: str | None
    snapshot_source_status: str | None
    timestamp_evidence_complete: bool


class QuantV2Feature(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    feature_name: str
    feature_id: str
    family: QuantV2Family
    timeframe: str
    symbol: str
    source_provider: str | None
    source_priority: int | None = Field(ge=1)
    lookback: int | None = Field(ge=1)
    candle_count: int = Field(ge=0)
    computed_at: datetime | None
    input_start_time: datetime | None
    input_end_time: datetime | None
    input_staleness_seconds: float | None = Field(ge=0)
    status: QuantV2FeatureStatus
    reason_if_invalid: str | None
    raw_value: float | str | None
    normalized_value: None
    bucket: None
    direction_hint: Literal["UP", "DOWN", "SIDEWAYS"] | None
    confidence_hint: None
    risk_hint: None
    explanation_short: str
    explanation_detail: str
    influence_mode: Literal["SHADOW_ONLY"]
    methodology_version: Literal["quant-v2-shadow-v0"]
    data_quality: QuantV2FeatureDataQuality
    no_lookahead_assertion: bool

    @model_validator(mode="after")
    def validate_health_reason(self) -> QuantV2Feature:
        if self.status == QuantV2FeatureStatus.VALID and self.reason_if_invalid is not None:
            raise ValueError("VALID Quant V2 features must not include an invalid reason.")
        if self.status != QuantV2FeatureStatus.VALID and not self.reason_if_invalid:
            raise ValueError("Non-VALID Quant V2 features require an invalid reason.")
        return self


class QuantV2Block(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    schema_version: Literal["quant_v2.0"]
    status: QuantV2Status
    influence_mode: Literal["SHADOW_ONLY"]
    feature_methodology_version: Literal["quant-v2-shadow-v0"]
    computed_at_utc: datetime | None
    symbol: str
    normalized_symbol: str
    timeframe: str
    reference_close_utc: datetime | None
    input_staleness_seconds: float | None = Field(ge=0)
    no_lookahead_assertion: bool
    feature_count: Literal[0, 4]
    degraded_count: int = Field(ge=0, le=4)
    features: list[QuantV2Feature]
    plain_english: Literal[
        "Shadow diagnostics — evidence only, not used in the decision yet. "
        "Not a trade command. Not financial advice. Not profitability evidence. Not accuracy."
    ]
    not_trade_command: Literal[True]
    not_financial_advice: Literal[True]

    @model_validator(mode="after")
    def validate_feature_counts(self) -> QuantV2Block:
        actual_degraded_count = sum(
            feature.status != QuantV2FeatureStatus.VALID for feature in self.features
        )
        if self.status == QuantV2Status.DISABLED:
            if self.features or self.feature_count or self.degraded_count:
                raise ValueError("DISABLED Quant V2 must contain no features.")
        elif len(self.features) != 4 or self.feature_count != 4:
            raise ValueError("Enabled Quant V2 must contain exactly four features.")
        if self.status == QuantV2Status.ACTIVE and (
            actual_degraded_count or self.degraded_count or not self.no_lookahead_assertion
        ):
            raise ValueError("ACTIVE Quant V2 requires valid no-lookahead feature evidence.")
        if self.status == QuantV2Status.DEGRADED and (
            not actual_degraded_count or self.degraded_count < 1
        ):
            raise ValueError("DEGRADED Quant V2 requires degraded feature evidence.")
        return self


class DerivativesProviderSummaryStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    DEGRADED_PARTIAL = "DEGRADED_PARTIAL"
    UNSUPPORTED_INSTRUMENT = "UNSUPPORTED_INSTRUMENT"
    INSTRUMENT_INACTIVE = "INSTRUMENT_INACTIVE"
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    NO_VALID_METRIC = "NO_VALID_METRIC"


class DerivativesProviderSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Literal["BINANCE_USDM", "OKX_SWAP"]
    status: DerivativesProviderSummaryStatus
    valid_metric_count: int = Field(ge=0)
    total_metric_count: int = Field(ge=0)
    reason: str | None

    @model_validator(mode="after")
    def validate_reason_and_counts(self) -> DerivativesProviderSummary:
        if self.valid_metric_count > self.total_metric_count:
            raise ValueError("Valid derivatives metric count exceeds total count.")
        if self.status == DerivativesProviderSummaryStatus.AVAILABLE and self.reason is not None:
            raise ValueError("AVAILABLE derivatives provider summaries have no failure reason.")
        if self.status != DerivativesProviderSummaryStatus.AVAILABLE and not self.reason:
            raise ValueError("Non-AVAILABLE derivatives provider summaries require a reason.")
        if self.status == DerivativesProviderSummaryStatus.AVAILABLE and (
            self.total_metric_count == 0 or self.valid_metric_count != self.total_metric_count
        ):
            raise ValueError("AVAILABLE derivatives providers require all expected metrics valid.")
        if self.status == DerivativesProviderSummaryStatus.DEGRADED_PARTIAL and not (
            0 < self.valid_metric_count < self.total_metric_count
        ):
            raise ValueError("DEGRADED_PARTIAL requires mixed valid and invalid metrics.")
        return self


class DerivativesMetricResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    metric_id: Literal[
        "binance.funding.current_estimate",
        "binance.funding.settled",
        "binance.open_interest.current",
        "binance.open_interest.history.quantity",
        "binance.open_interest.history.quote_value",
        "okx.funding.current_estimate",
        "okx.funding.settled",
        "okx.open_interest.current.contracts",
        "okx.open_interest.current.base",
        "okx.open_interest.current.usd",
    ]
    family: Literal["FUNDING", "OPEN_INTEREST"]
    provider: Literal["BINANCE_USDM", "OKX_SWAP"]
    provider_endpoint: Literal[
        "/fapi/v1/premiumIndex",
        "/fapi/v1/fundingRate",
        "/fapi/v1/openInterest",
        "/futures/data/openInterestHist",
        "/api/v5/public/funding-rate",
        "/api/v5/public/funding-rate-history",
        "/api/v5/public/open-interest",
    ]
    provider_instrument: str = Field(min_length=1)
    normalized_symbol: str = Field(min_length=1)
    contract_type: Literal["USDT_LINEAR_PERPETUAL", "CONTRACT_MISMATCH", "UNKNOWN"]
    margin_asset: str = Field(min_length=1)
    settlement_asset: str = Field(min_length=1)
    timeframe_or_period: str | None
    event_time: datetime | None
    interval_start: datetime | None
    interval_end: datetime | None
    interval_final: bool
    fetched_at_utc: datetime
    prediction_as_of_utc: datetime
    input_staleness_seconds: float | None = Field(ge=0)
    status: Literal[
        "VALID",
        "INSUFFICIENT_HISTORY",
        "STALE_INPUT",
        "PROVIDER_UNAVAILABLE",
        "UNSUPPORTED_INSTRUMENT",
        "CONTRACT_MISMATCH",
        "INSTRUMENT_INACTIVE",
        "PARTIAL_INTERVAL",
        "INVALID_UNIT",
        "COMPUTE_ERROR",
        "DEGRADED",
    ]
    reason_if_invalid: str | None
    raw_value: float | None
    normalized_value: None
    bucket: None
    direction_hint: None
    confidence_hint: None
    risk_hint: None
    unit: Literal[
        "FRACTION_PER_INTERVAL",
        "PROVIDER_NATIVE_CONTRACT_QUANTITY",
        "USDT_NOTIONAL",
        "CONTRACTS",
        "BASE_ASSET_QUANTITY",
        "USD_NOTIONAL",
    ]
    source_count: int = Field(ge=0)
    provider_priority: int = Field(ge=1)
    influence_mode: Literal["SHADOW_ONLY"]
    methodology_version: Literal["deriv-intel-shadow-v0"]
    no_lookahead_assertion: bool

    @field_validator(
        "event_time",
        "interval_start",
        "interval_end",
        "fetched_at_utc",
        "prediction_as_of_utc",
    )
    @classmethod
    def validate_metric_timestamps(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return ensure_utc_datetime(value, "derivatives metric timestamp")

    @model_validator(mode="after")
    def validate_metric_reason(self) -> DerivativesMetricResponse:
        if self.status == "VALID" and self.reason_if_invalid is not None:
            raise ValueError("VALID derivatives metrics have no invalid reason.")
        if self.status != "VALID" and not self.reason_if_invalid:
            raise ValueError("Non-VALID derivatives metrics require an invalid reason.")
        return self


class DerivativesComparability(BaseModel):
    model_config = ConfigDict(extra="forbid")

    semantic_class: Literal["CURRENT_FUNDING", "CURRENT_OPEN_INTEREST"]
    left_provider: Literal["BINANCE_USDM"]
    right_provider: Literal["OKX_SWAP"]
    comparable: bool
    reason: str = Field(min_length=1)


class DerivativesIntelligenceBlock(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    schema_version: Literal["deriv-intel.v0"]
    influence_mode: Literal["SHADOW_ONLY"]
    decision_influence_frac: Literal[0.0]
    methodology_version: Literal["deriv-intel-shadow-v0"]
    normalized_symbol: str = Field(min_length=1)
    core_prediction_as_of_utc: datetime
    observation_as_of_utc: datetime | None
    block_status: Literal["ACTIVE", "DEGRADED", "UNAVAILABLE", "DISABLED"]
    provider_summary: list[DerivativesProviderSummary]
    metrics: list[DerivativesMetricResponse]
    comparability: list[DerivativesComparability]
    disagreement: list[JsonObject] = Field(max_length=0)
    warnings: list[str]
    not_trade_command: Literal[True]
    not_financial_advice: Literal[True]
    plain_english: Literal["Derivatives context — observe only, not used in the decision."]

    @field_validator("core_prediction_as_of_utc", "observation_as_of_utc")
    @classmethod
    def validate_block_timestamps(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return ensure_utc_datetime(value, "derivatives block timestamp")

    @model_validator(mode="after")
    def validate_block_state(self) -> DerivativesIntelligenceBlock:
        available = sum(
            item.status == DerivativesProviderSummaryStatus.AVAILABLE
            for item in self.provider_summary
        )
        if self.block_status == "DISABLED":
            if self.observation_as_of_utc is not None or self.provider_summary or self.metrics:
                raise ValueError("DISABLED derivatives block contains no observation evidence.")
        elif self.observation_as_of_utc is None:
            raise ValueError("Enabled derivatives blocks require an observation timestamp.")
        elif {item.provider for item in self.provider_summary} != {
            "BINANCE_USDM",
            "OKX_SWAP",
        } or len(self.provider_summary) != 2:
            raise ValueError("Enabled derivatives blocks require both provider summaries.")
        if self.block_status == "ACTIVE" and available != len(self.provider_summary):
            raise ValueError("ACTIVE derivatives block requires every provider available.")
        if self.block_status == "DEGRADED" and not 0 < available < len(self.provider_summary):
            raise ValueError("DEGRADED derivatives block requires mixed provider availability.")
        if self.block_status == "UNAVAILABLE" and available:
            raise ValueError("UNAVAILABLE derivatives block cannot have an available provider.")
        return self


DerivativesIntelligenceBlockV0 = DerivativesIntelligenceBlock


class DerivativesProviderSummaryV1(DerivativesProviderSummary):
    provider: Literal["OKX_SWAP"]


class DerivativesMetricResponseV1(DerivativesMetricResponse):
    metric_id: Literal[
        "okx.funding.current_estimate",
        "okx.open_interest.current.contracts",
        "okx.open_interest.current.base",
        "okx.open_interest.current.usd",
    ]
    provider: Literal["OKX_SWAP"]
    methodology_version: Literal["deriv-intel-okx-shadow-v1"]


_REQUIRED_V1_OKX_METRIC_IDS = frozenset(
    {
        "okx.funding.current_estimate",
        "okx.open_interest.current.contracts",
        "okx.open_interest.current.base",
        "okx.open_interest.current.usd",
    }
)


class DerivativesIntelligenceBlockV1(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    schema_version: Literal["deriv-intel.v1"]
    influence_mode: Literal["SHADOW_ONLY"]
    decision_influence_frac: Literal[0.0]
    methodology_version: Literal["deriv-intel-okx-shadow-v1"]
    provider_policy_version: Literal["deriv-provider-policy-okx-only-v1"]
    normalized_symbol: str = Field(min_length=1)
    core_prediction_as_of_utc: datetime
    observation_as_of_utc: datetime | None
    block_status: Literal["ACTIVE", "DEGRADED", "UNAVAILABLE", "DISABLED"]
    provider_summary: list[DerivativesProviderSummaryV1]
    metrics: list[DerivativesMetricResponseV1]
    comparability: list[DerivativesComparability] = Field(max_length=0)
    disagreement: list[JsonObject] = Field(max_length=0)
    warnings: list[str]
    not_trade_command: Literal[True]
    not_financial_advice: Literal[True]
    plain_english: Literal["Derivatives context — observe only, not used in the decision."]

    @field_validator("core_prediction_as_of_utc", "observation_as_of_utc")
    @classmethod
    def validate_block_timestamps(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return ensure_utc_datetime(value, "derivatives block timestamp")

    @model_validator(mode="after")
    def validate_v1_block_state(self) -> DerivativesIntelligenceBlockV1:
        if self.block_status == "DISABLED":
            if (
                self.observation_as_of_utc is not None
                or self.provider_summary
                or self.metrics
                or self.comparability
                or self.disagreement
            ):
                raise ValueError("DISABLED v1 derivatives block contains no observation evidence.")
            return self
        if self.observation_as_of_utc is None:
            raise ValueError("Enabled v1 derivatives blocks require an observation timestamp.")
        if len(self.provider_summary) != 1:
            raise ValueError("Enabled v1 derivatives blocks require one OKX provider summary.")

        summary = self.provider_summary[0]
        metric_ids = [metric.metric_id for metric in self.metrics]
        if len(metric_ids) != len(set(metric_ids)):
            raise ValueError("V1 derivatives metrics must not duplicate required metric IDs.")
        metric_id_set = set(metric_ids)
        valid_metric_ids = {
            metric.metric_id for metric in self.metrics if metric.status == "VALID"
        }
        valid_count = len(valid_metric_ids)
        if summary.valid_metric_count != valid_count or summary.total_metric_count != 4:
            raise ValueError("V1 provider summary counters must match OKX metrics.")
        if not metric_id_set <= _REQUIRED_V1_OKX_METRIC_IDS:
            raise ValueError("V1 derivatives metrics must be approved OKX metric IDs.")

        if self.block_status == "ACTIVE":
            if (
                summary.status != DerivativesProviderSummaryStatus.AVAILABLE
                or summary.valid_metric_count != summary.total_metric_count
                or valid_metric_ids != _REQUIRED_V1_OKX_METRIC_IDS
                or metric_id_set != _REQUIRED_V1_OKX_METRIC_IDS
            ):
                raise ValueError(
                    "ACTIVE v1 derivatives block requires complete valid OKX evidence."
                )
        elif self.block_status == "DEGRADED":
            if not (
                summary.status == DerivativesProviderSummaryStatus.DEGRADED_PARTIAL
                and 0 < valid_count < 4
            ):
                raise ValueError(
                    "DEGRADED v1 derivatives block requires partial valid OKX evidence."
                )
        elif self.block_status == "UNAVAILABLE":
            if (
                summary.status
                in {
                    DerivativesProviderSummaryStatus.AVAILABLE,
                    DerivativesProviderSummaryStatus.DEGRADED_PARTIAL,
                }
                or valid_count != 0
            ):
                raise ValueError("UNAVAILABLE v1 derivatives block cannot contain valid evidence.")
        return self


DerivativesIntelligenceBlockResponse = Annotated[
    DerivativesIntelligenceBlockV0 | DerivativesIntelligenceBlockV1,
    Field(discriminator="schema_version"),
]


class HorizonProbability(BaseModel):
    model_config = ConfigDict(extra="allow")

    p_up_frac: float
    p_down_frac: float
    p_timeout_frac: float
    p_up_user_norm_frac: float | None = None
    p_down_user_norm_frac: float | None = None
    confidence_frac: float = 0.0
    news_confidence_adj_frac: float = 0.0
    status: str = "OK"
    null_reason: str | None = None

    @model_validator(mode="after")
    def validate_invariant(self) -> HorizonProbability:
        from crypto_probability_engine.utils.invariants import validate_probability_triplet

        validate_probability_triplet(self.p_up_frac, self.p_down_frac, self.p_timeout_frac)
        return self


class ProbabilityState(BaseModel):
    model_config = ConfigDict(extra="allow")

    schema_version: str
    horizons: dict[str, HorizonProbability]
    calibration_status: str
    null_reason: str | None = None


class DetailView(BaseModel):
    model_config = ConfigDict(extra="allow")

    symbol: str
    run_id: str
    analysis_mode: AnalysisMode
    sections: list[str]
    metrics_detail: JsonObject = Field(default_factory=dict)
    probability_detail: JsonObject = Field(default_factory=dict)
    score_detail: JsonObject = Field(default_factory=dict)
    risk_detail: JsonObject = Field(default_factory=dict)
    liquidity_execution_detail: JsonObject = Field(default_factory=dict)
    data_quality_detail: JsonObject = Field(default_factory=dict)
    invalidation_detail: JsonObject = Field(default_factory=dict)
    decision_brief: JsonObject = Field(default_factory=dict)
    news_detail: JsonObject = Field(default_factory=dict)
    macro_detail: JsonObject = Field(default_factory=dict)
    debug_lite: JsonObject = Field(default_factory=dict)


class VolatilityReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    realized_vol: float | None = None
    note: str


class DecisionBrief(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["NO_TRADE", "WATCHLIST", "SPOT_WATCH"]
    symbol: str
    normalized_symbol: str
    timeframe_label: str
    horizon_label: str
    horizon_bars: int
    probability_explanation: str | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    uncalibrated_banner: str | None = Field(default=None, exclude_if=lambda value: value is None)
    model_readiness_label: str | None = Field(default=None, exclude_if=lambda value: value is None)
    probability_type: Literal[
        "UNCALIBRATED_HEURISTIC_6BAR_OUTCOME",
        "DESCRIPTIVE_REFERENCE_6BAR_INSIDE_BAND_FREQUENCY",
    ]
    model_readiness: str
    calibration_status: str | None
    reliability_status: str | None
    calibration_status_reason: Literal["NO_SCORED_COHORT_BY_DESIGN"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    reliability_status_reason: Literal["NO_SCORED_COHORT_BY_DESIGN"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    profitability_claim: Literal[False]
    state_summary: str
    key_reasons: list[str]
    hard_blockers: list[str]
    watchlist_triggers: list[str]
    invalidation_conditions: list[str]
    volatility_reference: VolatilityReference
    risk_note: str
    disclaimer: str

    @model_validator(mode="after")
    def reference_status_nullability_matches_probability_type(self) -> DecisionBrief:
        is_reference = (
            self.probability_type == "DESCRIPTIVE_REFERENCE_6BAR_INSIDE_BAND_FREQUENCY"
        )
        statuses = (self.calibration_status, self.reliability_status)
        reasons = (self.calibration_status_reason, self.reliability_status_reason)
        if is_reference:
            if any(status is not None for status in statuses) or any(
                reason != "NO_SCORED_COHORT_BY_DESIGN" for reason in reasons
            ):
                raise ValueError("served reference statuses are null with design reasons")
        elif any(status is None for status in statuses) or any(
            reason is not None for reason in reasons
        ):
            raise ValueError("heuristic statuses are strings without design reasons")
        return self


class SkillEvidenceResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verdict: Literal[
        "INSUFFICIENT_EVIDENCE",
        "SKILL_DEMONSTRATED",
        "NO_DEMONSTRATED_SKILL",
    ]
    n: int = Field(ge=0)
    observed_directional_rate: float | None = Field(default=None, ge=0.0, le=1.0)


class LeanReferenceCell(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str
    timeframe: str
    venue: str


class LeanReferenceHorizon(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["UNAVAILABLE"]
    reason: str


LeanReferenceReason = Literal[
    "NOT_NAMED_CELL", "VENUE_NOT_BINANCE", "TIMEFRAME_UNSUPPORTED", "BAND_UNAVAILABLE",
    "WINDOW_SHORT", "WINDOW_MALFORMED", "K_MISMATCH", "BARS_OUT_OF_RANGE",
    "SNAPSHOT_MISMATCH", "SHORT_SNAPSHOT", "HISTORY_FAILED", "HISTORY_INVALID",
    "HISTORY_CONFLICT",
]


class LeanReferenceDisplay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    count_line: str
    direction_line: str
    overlap_line: str
    honesty_line: str
    extended_line: str
    retention_line: str | None
    history_line: str | None


class LeanReferenceState(BaseModel):
    model_config = ConfigDict(extra="forbid", serialize_by_alias=True)

    schema_name: Literal["lean-reference-state.v1"] = Field(alias="schema")
    status: Literal["SERVED", "UNAVAILABLE"]
    reason: LeanReferenceReason | None
    methodology_version: Literal["reference-pooled-tk-v1"]
    served_methodology_version: Literal["reference-pooled-tk-v1", "heuristic-v1-wave4b0"]
    cell: LeanReferenceCell
    h_extended: LeanReferenceHorizon
    prediction_ledger: Literal["NOT_RECORDED_BY_DESIGN", "HEURISTIC_COHORT"]
    display: LeanReferenceDisplay

    @model_validator(mode="after")
    def reason_matches_status(self) -> LeanReferenceState:
        if (self.status == "SERVED") != (self.reason is None):
            raise ValueError("reference reason is null exactly when status is SERVED")
        if (self.status == "SERVED") != isinstance(self.display.history_line, str):
            raise ValueError("history_line is a string exactly when the reference is served")
        if (self.status == "SERVED") != isinstance(self.display.retention_line, str):
            raise ValueError("retention_line is a string exactly when the reference is served")
        return self


class RiskLineDisplay(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    title: str
    line: str


class AvailableRiskLineDisplay(RiskLineDisplay):
    figure: str = Field(pattern=r"^[0-9]+,[0-9]%$")
    caveat_line: str
    honesty_line: str
    validation_line: str


class RiskLine(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, allow_inf_nan=False, serialize_by_alias=True
    )

    schema_name: Literal["risk-line.v1"] = Field(alias="schema")
    status: Literal["AVAILABLE", "UNAVAILABLE"]
    reason: Literal[
        "EPISTEMIC_NOT_ALLOW", "NOT_LIVE_DATA", "VENUE_NOT_BINANCE", "PEGGED_COIN",
        "IMPLAUSIBLE_SCALE",
    ] | None
    timeframe: Literal["4H"]
    horizon_hours: Literal[24]
    quantile_p: Literal[0.05]
    validated: Literal[False]
    anchor_close_utc: UtcSecond | None
    loss_frac: Annotated[float, Field(gt=0, lt=1)] | None
    loss_pct_1dp: Annotated[str, Field(pattern=r"^[0-9]+\.[0-9]$")] | None
    display: AvailableRiskLineDisplay | RiskLineDisplay

    @field_validator("validated", mode="before")
    @classmethod
    def require_false(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("validated must be false")
        return False

    @field_validator("anchor_close_utc")
    @classmethod
    def validate_anchor(cls, value: str | None) -> str | None:
        if value is not None:
            datetime.fromisoformat(value)
        return value

    @model_validator(mode="after")
    def check_status_fields(self) -> RiskLine:
        available = self.status == "AVAILABLE"
        if available != (self.reason is None):
            raise ValueError("risk line reason is null exactly when available")
        if available != isinstance(self.display, AvailableRiskLineDisplay):
            raise ValueError("risk line display does not match status")
        for field in (self.anchor_close_utc, self.loss_frac, self.loss_pct_1dp):
            if available != (field is not None):
                raise ValueError("risk line estimates and anchor are present only when available")
        return self


class FirstScreenData(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    label: str
    word: str
    tone: Literal["ok", "warn", "bad"]
    text: str


class NoTradeDisplay(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    headline: str
    reason_lines: list[str] = Field(min_length=1)
    framing: str


class OldChancesDisplay(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    title: str
    rows: list[Annotated[list[str], Field(min_length=2, max_length=2)]] = Field(
        min_length=3, max_length=3
    )
    headline: str
    lines: list[str] = Field(min_length=2, max_length=2)
    source_line: str
    disclaimer: str


class FirstScreen(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, serialize_by_alias=True)

    schema_name: Literal["first-screen.v1"] = Field(alias="schema")
    data: FirstScreenData
    no_trade: NoTradeDisplay | None
    old_chances: OldChancesDisplay | None


class BoardFalls(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    blocks: int = Field(ge=0, le=5)
    averaged: int = Field(ge=1)
    span: str
    fall: str | None
    level: str
    line: str

    @model_validator(mode="after")
    def no_block_without_a_fall(self) -> BoardFalls:
        if self.blocks and self.fall is None:
            raise ValueError("red blocks need a fall")
        return self


class BoardExample(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    amount_vnd: Literal[1_000_000]
    loss_over_vnd: int = Field(ge=1_000, lt=1_000_000, multiple_of=1_000)
    line: str


class BoardAge(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    from_utc: UtcSecond
    old_from_utc: UtcSecond
    over_from_utc: UtcSecond

    @model_validator(mode="after")
    def in_order(self) -> BoardAge:
        start, old, over = (
            datetime.fromisoformat(value)
            for value in (self.from_utc, self.old_from_utc, self.over_from_utc)
        )
        if not start < old < over:
            raise ValueError("a result counts first, then gets old, then is over")
        return self


class BoardDisplay(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, serialize_by_alias=True)

    schema_name: Literal["board-display.v1"] = Field(alias="schema")
    falls: BoardFalls | None
    example: BoardExample | None
    loss_note: str | None
    age: BoardAge | None

    @model_validator(mode="after")
    def beside_a_figure_together(self) -> BoardDisplay:
        if (self.example is None) != (self.loss_note is None):
            raise ValueError("the example and the note stand beside the same figure")
        if self.example is not None and self.age is None:
            raise ValueError("a figure has its times")
        return self


class ChancesSource(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    line: str
    before_tiles: bool


class ChancesTile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    key: Literal["up", "still", "down"]
    label: str
    figure: Annotated[str, Field(pattern=r"^[0-9]+(,[0-9]+)?%$")]


_BORROWED = ("mượn từ coin khác", "mượn từ đồng đô la khác")
_OFF_THE_DOLLAR = (
    "có thể sai nhiều: giá đang thấp hơn hẳn 1 đô",
    "có thể sai nhiều: giá vừa rớt xa khỏi 1 đô rồi về lại",
)


class ChancesBoard(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    title: str
    caution: Literal[(*_BORROWED, *_OFF_THE_DOLLAR)] | None
    widths: list[Annotated[float, Field(ge=0, le=100)]] = Field(min_length=3, max_length=3)
    labels: list[str] = Field(min_length=3, max_length=3)
    over_from_utc: UtcSecond

    @model_validator(mode="after")
    def widths_fill_the_bar(self) -> ChancesBoard:
        if not isclose(sum(self.widths), 100.0, rel_tol=0.0, abs_tol=1e-10):
            raise ValueError("chances board widths must add to 100")
        return self


class ChancesShares(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    up: float = Field(ge=0, le=1)
    still: float = Field(ge=0, le=1)
    down: float = Field(ge=0, le=1)


class ChancesRaw(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    shares: ChancesShares
    flags: list[str]
    K_used: int = Field(ge=0)
    T: int = Field(ge=0)
    D: int = Field(ge=0)
    way: Literal["P", "N", "S", "CE", "CH"]
    rung: Literal["H", "E", "FLAT"]
    size_from: str
    band: float = Field(ge=0, allow_inf_nan=False)
    provider: Literal["binance", "okx"]
    constants_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class Chances(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, serialize_by_alias=True)

    schema_name: Literal["chances.v1"] = Field(alias="schema")
    timeframe: Literal["15m", "1H", "4H", "1D", "1W", "1M"]
    title: str
    title_over: str | None
    span_line: str
    span_line_over: str | None
    notices: list[str]
    source: ChancesSource
    join_line: str | None
    tiles: list[ChancesTile] = Field(min_length=3, max_length=3)
    half_line: str
    still_line: str | None
    closing_line: str
    board: ChancesBoard | None
    age: BoardAge | None
    raw: ChancesRaw

    @model_validator(mode="after")
    def validate_display(self) -> Chances:
        if [tile.key for tile in self.tiles] != ["up", "still", "down"]:
            raise ValueError("chances tiles must be ordered up, still, down")
        if self.timeframe == "4H":
            if self.board is None:
                raise ValueError("4H chances need their board")
            if self.board.caution not in _OFF_THE_DOLLAR and self.source.before_tiles != (
                self.board.caution is not None
            ):
                raise ValueError("4H chances board and source must agree on borrowing")
        elif self.board is not None:
            raise ValueError("chances board is only available for 4H")
        return self


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: ErrorEnvelope
    chances: Chances | None = None


class AnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str
    run_id: str
    symbol: str
    normalized_symbol: str
    asset_class: AssetClass
    analysis_mode: AnalysisMode
    timeframes: JsonObject
    as_of_utc: datetime
    provider_state: JsonObject
    data_quality: JsonObject
    market_features: JsonObject
    liquidity_state: JsonObject
    execution_realism: JsonObject
    quant_compute_state: JsonObject
    epistemic_sufficiency_state: JsonObject
    probability_state: ProbabilityState
    horizon_timeout_state: JsonObject
    risk_arbiter_state: JsonObject
    tail_risk_state: JsonObject
    calibration_state: JsonObject
    macro_context: JsonObject
    micro_news_context: JsonObject
    news_addon_state: JsonObject
    news_evidence: JsonObject
    news_materiality_state: JsonObject
    event_horizon_state: JsonObject
    narrative_state: JsonObject
    novelty_surprise_state: JsonObject
    source_confidence_state: JsonObject
    information_state: JsonObject
    catalyst_state: JsonObject
    score_stack: JsonObject
    trend_summary: JsonObject
    decision_brief: DecisionBrief
    decision_synthesis: JsonObject = Field(default_factory=dict)
    # One authoritative view (plan §14.1); human route only, so the automation analysis has none.
    decision_view: JsonObject | None = None
    ng_serving: JsonObject | None = None
    quant_v2: QuantV2Block
    derivatives_intelligence: DerivativesIntelligenceBlockResponse
    frontend_display: JsonObject
    detail_view: DetailView
    gate_result: JsonObject
    skill_evidence: SkillEvidenceResponse | None = None
    reference_state: LeanReferenceState | None = None
    risk_line: RiskLine | None = None
    first_screen: FirstScreen | None = None
    board_display: BoardDisplay | None = None
    chances: Chances | None = None
    debug: JsonObject
    analysis_hash: str

    @field_validator("as_of_utc")
    @classmethod
    def validate_as_of_utc(cls, value: datetime) -> datetime:
        return ensure_utc_datetime(value, "as_of_utc")

    @model_validator(mode="after")
    def validate_contract_invariants(self) -> AnalysisResponse:
        payload = self.model_dump(mode="json")
        ensure_json_sentinel_rules(payload)
        validate_probability_state(payload["probability_state"])
        return self


def validate_analysis_response(payload: JsonObject) -> AnalysisResponse:
    return AnalysisResponse.model_validate(payload)
