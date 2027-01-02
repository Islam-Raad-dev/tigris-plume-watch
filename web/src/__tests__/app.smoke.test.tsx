import { render, screen } from '@testing-library/react';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from '../api/client';
import { App } from '../App';
import { realApiFixtures } from '../test/fixtures/apiFixtures';

describe('App scaffold and RTL shell smoke test', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('declares Arabic RTL attributes in index.html', () => {
    const html = readFileSync(resolve(process.cwd(), 'index.html'), 'utf8');
    expect(html).toContain('<html lang="ar" dir="rtl">');
    expect(html).toContain('<title>مرصد بقعة دجلة</title>');
  });

  it('renders the brand links, primary landmark, and live status badge on Home', async () => {
    vi.spyOn(apiClient, 'getStatus').mockResolvedValue(realApiFixtures.statusLiveStale);
    vi.spyOn(apiClient, 'getRiverGeometry').mockResolvedValue(realApiFixtures.riverGeometry);
    vi.spyOn(apiClient, 'getPreviewMetadata').mockResolvedValue(realApiFixtures.previewMetaApr05);

    render(<App />);
    expect(screen.getAllByRole('link', { name: 'مرصد بقعة دجلة' }).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole('main')).toHaveAttribute('id', 'main-content');
    expect(
      await screen.findByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' }),
    ).toBeInTheDocument();
  });
});
