import { render, screen } from '@testing-library/react';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { App } from '../App';

describe('App scaffold and RTL shell smoke test', () => {
  it('declares Arabic RTL attributes in index.html', () => {
    const html = readFileSync(resolve(process.cwd(), 'index.html'), 'utf8');
    expect(html).toContain('<html lang="ar" dir="rtl">');
    expect(html).toContain('<title>مرصد بقعة دجلة</title>');
  });

  it('renders the brand links and primary landmark on Home', () => {
    render(<App />);
    expect(screen.getAllByRole('link', { name: 'مرصد بقعة دجلة' }).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole('main')).toHaveAttribute('id', 'main-content');
  });
});
