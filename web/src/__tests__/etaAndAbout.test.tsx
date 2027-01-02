import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiClientError, apiClient } from '../api/client';
import type { EtaResponse } from '../api/types';
import { AboutPage } from '../pages/AboutPage';
import { EtaPage } from '../pages/EtaPage';
import { realApiFixtures } from '../test/fixtures/apiFixtures';

describe('Arrival Time screen (F3.4, FE-13, ADR-015 #5): hours only & approximate disclaimer', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('requests hours-only /api/v1/eta, lists Al-Suwaira to Kut in hours only, and shows the backend disclaimer', async () => {
    const etaSpy = vi
      .spyOn(apiClient, 'getEta')
      .mockResolvedValue(realApiFixtures.etaHoursOnly);

    render(
      <MemoryRouter>
        <EtaPage />
      </MemoryRouter>,
    );

    expect(
      await screen.findByText('تقديرات تقريبية غير معايرة ميدانياً'),
    ).toBeInTheDocument();
    expect(etaSpy).toHaveBeenCalledWith({}, expect.any(AbortSignal));
    expect(screen.getByText(realApiFixtures.etaHoursOnly.disclaimer_ar)).toBeInTheDocument();

    const table = screen.getByRole('table');
    expect(within(table).getByText('الصويرة')).toBeInTheDocument();
    expect(within(table).getByText('17.5–29.2')).toBeInTheDocument();
    expect(within(table).getByText('العزيزية')).toBeInTheDocument();
    expect(within(table).getByText('26.1–43.5')).toBeInTheDocument();
    expect(within(table).getByText('الزبيدية')).toBeInTheDocument();
    expect(within(table).getByText('33.7–56.2')).toBeInTheDocument();
    expect(within(table).getByText('النعمانية')).toBeInTheDocument();
    expect(within(table).getByText('46.9–78.1')).toBeInTheDocument();
    expect(within(table).getByText('الكوت')).toBeInTheDocument();
    expect(within(table).getByText('60.7–101.1')).toBeInTheDocument();
  });

  it('NEVER renders arrival timestamps or dates on /eta even if present on station payloads', async () => {
    const etaWithDates: EtaResponse = {
      ...realApiFixtures.etaHoursOnly,
      stations: realApiFixtures.etaHoursOnly.stations.map((station) => ({
        ...station,
        estimated_arrival_start_baghdad: '2026-04-06T04:30:00+03:00',
        estimated_arrival_end_baghdad: '2026-04-06T16:12:00+03:00',
      })),
    };
    vi.spyOn(apiClient, 'getEta').mockResolvedValue(etaWithDates);

    render(
      <MemoryRouter>
        <EtaPage />
      </MemoryRouter>,
    );

    await screen.findByText('الصويرة');
    expect(screen.queryByText(/2026-04-06/)).not.toBeInTheDocument();
    expect(screen.queryByText(/04:30/)).not.toBeInTheDocument();
  });

  it('shows retryable Arabic error alert when /api/v1/eta fails and recovers on retry', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'getEta')
      .mockRejectedValueOnce(
        new ApiClientError({
          status: 503,
          errorCode: 'HTTP_503',
          detail: 'Unavailable',
          messageAr: 'تعذّر جلب جدول زمن الوصول حالياً.',
        }),
      )
      .mockResolvedValueOnce(realApiFixtures.etaHoursOnly);

    render(
      <MemoryRouter>
        <EtaPage />
      </MemoryRouter>,
    );

    expect(
      await screen.findByRole('heading', { level: 2, name: 'تعذّر تحميل بيانات زمن الوصول' }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'إعادة المحاولة' }));
    expect(await screen.findByText('الصويرة')).toBeInTheDocument();
  });
});

describe('About screen (F3.4, C-11, FRONTEND_PRD.md §6): method, sources, verified metrics, and disclosures', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('shows all mandatory PRD §6 disclosures, verified report metrics with dataset/period, and zero forbidden wording', async () => {
    vi.spyOn(apiClient, 'getHealth').mockResolvedValue(realApiFixtures.health);

    const { container } = render(
      <MemoryRouter>
        <AboutPage />
      </MemoryRouter>,
    );

    expect(screen.getByRole('heading', { level: 1, name: 'عن المشروع' })).toBeInTheDocument();

    // Mandatory PRD §6 disclosures: AI labels (not ground truth), single event, replay, no alerts, limits
    expect(screen.getByText(/أُنتجت تصنيفات التقييم البصري بواسطة الذكاء الاصطناعي/)).toBeInTheDocument();
    expect(screen.getByText(/وليست حقيقة ميدانية أو مختبرية أو تسميات بشرية نهائية/)).toBeInTheDocument();
    expect(screen.getByText(/يغطي السجل حدثاً موثقاً واحداً فقط/)).toBeInTheDocument();
    expect(screen.getByText(/هي إعادة تشغيل تاريخية سببية لبيانات ماضية/)).toBeInTheDocument();
    expect(screen.getByText(/دون إرسال تنبيهات أو إشعارات/)).toBeInTheDocument();
    expect(screen.getByText('لا يتنبأ بنفوق الأسماك.')).toBeInTheDocument();
    expect(screen.getByText('لا يقيس السُمّية أو مستوى الأكسجين المذاب في المياه.')).toBeInTheDocument();
    expect(screen.getByText('لا يغني عن الفحص المختبري أو الميداني للمياه.')).toBeInTheDocument();

    // Verified metrics from reports/final_evaluation_ar.md with exact dataset & period
    expect(screen.getByText('1,001')).toBeInTheDocument();
    expect(screen.getByText('861')).toBeInTheDocument();
    expect(screen.getByText('3,282')).toBeInTheDocument();
    expect(screen.getByText('15 / 19 wide')).toBeInTheDocument();
    expect(screen.getByText('0 / 21 invalid')).toBeInTheDocument();
    expect(screen.getByText('0.682 / 0.789')).toBeInTheDocument();
    expect(screen.getByText('0.652 / 0.789')).toBeInTheDocument();

    // Optional live /api/v1/health summary renders cleanly when available
    expect(await screen.findByText('ملخص قاعدة البيانات المتصلة حالياً:')).toBeInTheDocument();

    // Strict PRD §6 negative content checks: never call non-event periods "false alarm" / "إنذار كاذب"
    const fullText = container.textContent ?? '';
    expect(fullText).not.toMatch(/إنذار كاذب|إنذارات كاذبة|false alarm/i);
  });

  it('remains completely readable even when optional /api/v1/health fails', async () => {
    vi.spyOn(apiClient, 'getHealth').mockRejectedValue(
      new ApiClientError({
        status: null,
        errorCode: 'NETWORK_ERROR',
        detail: 'Offline',
        messageAr: 'تعذّر الاتصال.',
        isNetworkError: true,
      }),
    );

    render(
      <MemoryRouter>
        <AboutPage />
      </MemoryRouter>,
    );

    expect(screen.getByRole('heading', { level: 1, name: 'عن المشروع' })).toBeInTheDocument();
    expect(screen.getByText('لا يتنبأ بنفوق الأسماك.')).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });
});
