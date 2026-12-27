"""Deterministic Arabic advisory templates for fish farmers (PRD P6 F8 & F9).

Status: REVISED DRAFT FOR OWNER REVIEW (PRD F8 requires owner review before broadcast).
Zero LLM free-text generation: every message is constructed deterministically from
fixed Arabic templates and verified numeric fields.
"""

from __future__ import annotations

from dataclasses import dataclass

from tpw.config import BAGHDAD_TZ
from tpw.rules.eta import format_eta_summary_ar
from tpw.rules.state_machine import RiskState, StateAssessment

DISCLAIMER_AR: str = (
    "تنبيه مهم: هذا المؤشر يعتمد على صور الأقمار الاصطناعية وبيانات الأمطار فقط؛ "
    "لا يتنبأ بنفوق الأسماك، ولا يقيس السمية أو الأكسجين، ولا يغني عن الفحص المختبري للمياه."
)

STATE_TITLES_AR: dict[RiskState, str] = {
    RiskState.NORMAL: "وضع اعتيادي (مؤشر بصري ومطري)",
    RiskState.WATCH: "حالة ترقّب (أمطار مرتفعة في حوض حمرين)",
    RiskState.CHECK_NOW: "فحص ميداني فوري (تغيّر بصري واسع في النهر)",
    RiskState.STALE: "بيانات قديمة — حالة النهر غير مؤكدة",
}

FIELD_CHECK_AR: dict[RiskState, str] = {
    RiskState.NORMAL: (
        "المتابعة اليومية المعتادة للأقفاص: راقب لون المياه ورائحتها وسلوك الأسماك عند السطح، "
        "وتأكد من جاهزية مضخات التهوية."
    ),
    RiskState.WATCH: (
        "يُنصح بزيادة المراقبة الميدانية خلال الأيام القادمة: افحص تغيّر لون أو عكارة المياه قرب "
        "الأقفاص، جهّز التهوية الاحتياطية، وتابع التحديثات المحلية لتصريف حمرين وديالى."
    ),
    RiskState.CHECK_NOW: (
        "افحص المياه ميدانياً فوراً قرب أقفاصك (اللون، الرائحة، العكارة السطحية، وسلوك الأسماك)، "
        "جهّز التهوية أو إجراءات الحماية المعتادة، وتواصل مع الجهات المحلية المختصة لفحص المياه."
    ),
    RiskState.STALE: (
        "لا تعتمد على غياب التنبيه كدليل أمان: افحص المياه ميدانياً بنفسك (اللون، الرائحة، "
        "العكارة، وحركة الأسماك) حتى تتوفر صورة فضائية صالحة جديدة."
    ),
}


@dataclass(frozen=True, slots=True)
class ArabicAdvisory:
    """Structured Arabic advisory containing all PRD F8 elements."""

    state: RiskState
    title_ar: str
    reason_ar: str
    last_valid_image_ar: str
    field_check_ar: str
    eta_summary_ar: str | None
    disclaimer_ar: str
    message_ar: str


def _format_age_ar(age_days: int | None) -> str:
    if age_days is None:
        return ""
    if age_days == 0:
        return " (اليوم)"
    if age_days == 1:
        return " (قبل يوم واحد)"
    if age_days == 2:
        return " (قبل يومين)"
    if 3 <= age_days <= 10:
        return f" (قبل {age_days} أيام)"
    return f" (قبل {age_days} يوماً)"


def _format_last_valid_image_ar(assessment: StateAssessment) -> str:
    if assessment.latest_valid_acquired_at is None:
        return "تاريخ آخر صورة فضائية صالحة: لا توجد صورة فضائية صالحة مسجّلة حتى الآن."
    bgd_dt = assessment.latest_valid_acquired_at.astimezone(BAGHDAD_TZ)
    formatted = bgd_dt.strftime("%Y-%m-%d %H:%M")
    age_str = _format_age_ar(assessment.image_age_days)
    return f"تاريخ آخر صورة فضائية صالحة: {formatted} بتوقيت بغداد{age_str}."


def _build_reason_ar(assessment: StateAssessment) -> str:
    parts: list[str] = []
    if assessment.state == RiskState.CHECK_NOW:
        width_pct = (
            0.0
            if assessment.plume_width_fraction is None
            else assessment.plume_width_fraction * 100.0
        )
        parts.append(
            f"رصدت الصورة الفضائية اسوداداً وعكارة غير معتادة أسفل مصب ديالى بعرض يقارب "
            f"{width_pct:.0f}% من عرض النهر."
        )
        if assessment.rain_flag_active and assessment.rain_peak_17d_in_prior_14d_mm is not None:
            parts.append(
                f"كما تترافق الحالة مع أمطار مرتفعة في حوض حمرين "
                f"(ذروة تراكم 17 يوماً بلغت {assessment.rain_peak_17d_in_prior_14d_mm:.1f} ملم)."
            )
        if not assessment.rain_data_available:
            if assessment.rain_flag_active:
                parts.append(
                    "ملاحظة بيانات: أحدث قراءات أمطار حمرين غير مكتملة أو غير محدّثة، "
                    "لكن راية الترقّب تبقى مفعّلة بناءً على الأمطار المسجّلة سابقاً."
                )
            else:
                parts.append(
                    "ملاحظة بيانات: تعذّر تحديث قراءات أمطار حمرين "
                    "(البيانات غير متوفرة أو غير مكتملة حالياً)."
                )
    elif assessment.state == RiskState.WATCH:
        peak_mm = assessment.rain_peak_17d_in_prior_14d_mm
        if peak_mm is not None:
            parts.append(
                f"تجاوز مجموع أمطار حوض حمرين خلال 17 يوماً عتبة المراقبة "
                f"(الذروة خلال آخر 14 يوماً: {peak_mm:.1f} ملم)، مما يرفع احتمال تغيّر نوعية "
                f"المياه الواردة من ديالى عند زيادة التصريف."
            )
        else:
            parts.append("راية أمطار حوض حمرين مفعّلة حالياً مما يستدعي الترقّب الميداني.")
        if not assessment.rain_data_available:
            parts.append(
                "تنبيه بيانات: أحدث قراءات أمطار حمرين غير مكتملة أو غير محدّثة، "
                "لكن راية الترقّب تبقى مفعّلة بناءً على الأمطار المسجّلة سابقاً."
            )
        if assessment.is_stale:
            parts.append(
                "تنبيه إضافي: لا توجد صورة فضائية صالحة خلال آخر 7 أيام (بسبب الغيوم أو تعذّر "
                "التصوير)، لذا يجب الاعتماد على الفحص الميداني."
            )
        elif "ANOMALOUS_BELOW_WIDTH_THRESHOLD" in assessment.reasons:
            parts.append(
                "ملاحظة: رُصد تغيّر لوني محصور بعرض أقل من نصف النهر في آخر صورة صالحة."
            )
    elif assessment.state == RiskState.STALE:
        parts.append(
            "لم تتوفر صورة فضائية صالحة لنهر دجلة خلال آخر 7 أيام (بسبب الغيوم أو انعكاس الشمس "
            "أو تأخر البيانات). هذه الحالة لا تعني أن النهر آمن، بل تعني تعذّر الرصد الفضائي."
        )
        if not assessment.rain_data_available:
            parts.append(
                "كما تعذّر تحديث قراءات أمطار حمرين (البيانات غير متوفرة أو غير مكتملة حالياً)."
            )
    else:  # NORMAL
        if assessment.rain_data_available:
            parts.append(
                "آخر صورة فضائية صالحة لم تُظهر بقعة داكنة واسعة تعبر معظم النهر، "
                "وأمطار حوض حمرين دون عتبة الترقّب."
            )
        else:
            parts.append(
                "آخر صورة فضائية صالحة لم تُظهر بقعة داكنة واسعة تعبر معظم النهر، "
                "لكن تعذّر تحديث قراءات أمطار حمرين (البيانات غير متوفرة أو غير مكتملة حالياً)؛ "
                "لذا لا يمكن تأكيد غياب الخطر المطري."
            )
        if "ANOMALOUS_BELOW_WIDTH_THRESHOLD" in assessment.reasons:
            parts.append(
                "ملاحظة: وُجد تغيّر لوني محدود بعرض أقل من نصف النهر في آخر صورة، "
                "ويُنصح بالانتباه الميداني المعتاد."
            )
        if "ANOMALOUS_WIDE_SUPPRESSED_BY_RAIN_GATE" in assessment.reasons:
            parts.append(
                "ملاحظة: رُصد تغيّر بصري واسع دون تفعيل راية أمطار حمرين "
                "(مقيّد بإعداد بوابة الأمطار)."
            )

    if assessment.latest_attempted_reject_reason is not None:
        parts.append(
            "ملاحظة تقنية: تم استبعاد أحدث مرور للقمر الاصطناعي لعدم صلاحية الصورة بصرياً "
            "(غيوم أو ظلال أو انعكاس شمس قوي)."
        )

    return " ".join(parts)


def render_arabic_advisory(
    assessment: StateAssessment,
    *,
    include_eta: bool | None = None,
) -> ArabicAdvisory:
    """Render a deterministic Arabic advisory covering all PRD F8 (and F9) requirements."""
    title_ar = STATE_TITLES_AR[assessment.state]
    reason_ar = _build_reason_ar(assessment)
    last_valid_image_ar = _format_last_valid_image_ar(assessment)
    field_check_ar = FIELD_CHECK_AR[assessment.state]

    show_eta = (assessment.state == RiskState.CHECK_NOW) if include_eta is None else include_eta
    eta_summary_ar = (
        format_eta_summary_ar(
            reference_utc=assessment.latest_valid_acquired_at,
            as_of_date=assessment.as_of_date,
        )
        if show_eta
        else None
    )

    sections = [
        f"الحالة: {title_ar}",
        f"السبب: {reason_ar}",
        last_valid_image_ar,
        f"الفحص الميداني المقترح: {field_check_ar}",
    ]
    if eta_summary_ar is not None:
        sections.append(eta_summary_ar)
    sections.append(DISCLAIMER_AR)

    message_ar = "\n\n".join(sections)
    return ArabicAdvisory(
        state=assessment.state,
        title_ar=title_ar,
        reason_ar=reason_ar,
        last_valid_image_ar=last_valid_image_ar,
        field_check_ar=field_check_ar,
        eta_summary_ar=eta_summary_ar,
        disclaimer_ar=DISCLAIMER_AR,
        message_ar=message_ar,
    )
