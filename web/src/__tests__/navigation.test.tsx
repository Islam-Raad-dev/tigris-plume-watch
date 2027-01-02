import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from '../api/client';
import { AppRoutes } from '../App';
import { realApiFixtures } from '../test/fixtures/apiFixtures';

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppRoutes />
    </MemoryRouter>,
  );
}

describe('RTL navigation shell, routes, mobile menu (FE-10), and 404 (FE-12)', () => {
  beforeEach(() => {
    vi.spyOn(apiClient, 'getStatus').mockResolvedValue(realApiFixtures.statusLiveStale);
    vi.spyOn(apiClient, 'getRiverGeometry').mockResolvedValue(realApiFixtures.riverGeometry);
    vi.spyOn(apiClient, 'getPreviewMetadata').mockResolvedValue(realApiFixtures.previewMetaApr05);
    vi.spyOn(apiClient, 'getObservations').mockResolvedValue(realApiFixtures.observationsRecent);
    vi.spyOn(apiClient, 'getObservationDetail').mockResolvedValue(
      realApiFixtures.observationDetailApr05,
    );
    vi.spyOn(apiClient, 'getRainHistory').mockResolvedValue(realApiFixtures.rainLiveDefault);
    vi.spyOn(apiClient, 'getHealth').mockResolvedValue(realApiFixtures.health);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders the skip link and all five primary navigation items', async () => {
    renderAt('/');

    const skipLink = screen.getByRole('link', { name: 'تخطّي إلى المحتوى الرئيسي' });
    expect(skipLink).toHaveAttribute('href', '#main-content');

    const primaryNav = screen.getByRole('navigation', { name: 'التنقل الرئيسي' });
    expect(within(primaryNav).getByRole('link', { name: 'الرئيسية' })).toHaveAttribute(
      'aria-current',
      'page',
    );
    expect(within(primaryNav).getByRole('link', { name: 'الأدلة' })).toBeInTheDocument();
    expect(within(primaryNav).getByRole('link', { name: 'إعادة نيسان 2026' })).toBeInTheDocument();
    expect(within(primaryNav).getByRole('link', { name: 'زمن الوصول' })).toBeInTheDocument();
    expect(within(primaryNav).getByRole('link', { name: 'عن المشروع' })).toBeInTheDocument();
    expect(
      await screen.findByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' }),
    ).toBeInTheDocument();
  });

  it('highlights Evidence for both /evidence and /evidence/:sceneId', async () => {
    renderAt('/evidence/S2C_38SMB_20260405_0_L2A');

    const primaryNav = screen.getByRole('navigation', { name: 'التنقل الرئيسي' });
    expect(within(primaryNav).getByRole('link', { name: 'الأدلة' })).toHaveAttribute(
      'aria-current',
      'page',
    );
    expect(await screen.findByText('S2C_38SMB_20260405_0_L2A')).toBeInTheDocument();
  });

  it('opens and closes the mobile menu, supports Escape, and closes on navigation', async () => {
    const user = userEvent.setup();
    renderAt('/');

    const toggleButton = screen.getByRole('button', { name: 'فتح القائمة' });
    expect(toggleButton).toHaveAttribute('aria-expanded', 'false');
    expect(toggleButton).toHaveAttribute('aria-controls', 'mobile-menu');

    await user.click(toggleButton);
    expect(toggleButton).toHaveAttribute('aria-expanded', 'true');
    expect(toggleButton).toHaveAccessibleName('إغلاق القائمة');

    const mobileNav = screen.getByRole('navigation', { name: 'قائمة التنقل' });
    expect(mobileNav).toBeVisible();

    await user.keyboard('{Escape}');
    expect(toggleButton).toHaveAttribute('aria-expanded', 'false');
    expect(toggleButton).toHaveFocus();

    await user.click(toggleButton);
    const mobileNavAgain = screen.getByRole('navigation', { name: 'قائمة التنقل' });
    await user.click(within(mobileNavAgain).getByRole('link', { name: 'عن المشروع' }));

    expect(screen.getByRole('heading', { level: 1, name: 'عن المشروع' })).toBeInTheDocument();
    expect(toggleButton).toHaveAttribute('aria-expanded', 'false');
  });

  it('renders the Arabic 404 screen for unknown paths with a working link back to Home', async () => {
    const user = userEvent.setup();
    renderAt('/does-not-exist');

    expect(screen.getByRole('heading', { level: 1, name: 'الصفحة غير موجودة' })).toBeInTheDocument();
    expect(screen.getByText('404')).toBeInTheDocument();

    const homeLink = screen.getByRole('link', { name: 'العودة إلى الرئيسية' });
    expect(homeLink).toHaveAttribute('href', '/');

    await user.click(homeLink);
    expect(
      await screen.findByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' }),
    ).toBeInTheDocument();
  });
});
