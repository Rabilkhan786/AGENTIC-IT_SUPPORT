import { expect, test } from '@playwright/test';

const VIEWPORTS = [
  { name: 'mobile-320', width: 320, height: 568, isDesktop: false },
  { name: 'mobile-360', width: 360, height: 800, isDesktop: false },
  { name: 'mobile-375', width: 375, height: 812, isDesktop: false },
  { name: 'mobile-390', width: 390, height: 844, isDesktop: false },
  { name: 'mobile-414', width: 414, height: 896, isDesktop: false },
  { name: 'tablet-768', width: 768, height: 1024, isDesktop: true },
  { name: 'desktop-1024', width: 1024, height: 768, isDesktop: true },
  { name: 'desktop-1366', width: 1366, height: 768, isDesktop: true },
  { name: 'desktop-1920', width: 1920, height: 1080, isDesktop: true },
];

test('Desktop & mobile AI Assistant layout, sidebar collapse, theme switch, and chat flow work across all viewports', async ({
  page,
}) => {
  await page.route('**/conversations**', async (route) => {
    const request = route.request();
    const method = request.method();
    const url = request.url();
    if (method === 'GET' && /\/conversations$/.test(url)) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          {
            id: 'synthetic-vpn',
            title: 'VPN issue',
            archived_at: null,
            created_at: '2026-12-28T00:00:00Z',
            updated_at: '2026-12-28T00:00:00Z',
          },
          {
            id: 'synthetic-wifi',
            title: 'Wi-Fi issue',
            archived_at: null,
            created_at: '2026-12-27T00:00:00Z',
            updated_at: '2026-12-27T00:00:00Z',
          },
        ]),
      });
      return;
    }
    if (method === 'GET' && /\/citations\//.test(url)) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          citation_id: 'synthetic-citation',
          source_kind: 'kb',
          title: 'Synthetic support guide',
          chunk_id: 'synthetic-chunk',
          source_url: null,
          anchor: 'Synthetic section',
          page_number: 1,
          content: 'Verified synthetic citation content',
        }),
      });
      return;
    }
    if (method === 'POST' && /\/conversations$/.test(url)) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ conversation_id: 'synthetic-conversation' }),
      });
      return;
    }
    if (method === 'POST' && /\/turns$/.test(url)) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          turn_id: 'synthetic-turn',
          status: 'completed',
          answer: 'Synthetic backend answer about closures.\n\nLine two',
          citations: [
            {
              id: 'synthetic-citation',
              ordinal: 1,
              source_kind: 'kb',
              title: 'Synthetic support guide',
              chunk_id: 'synthetic-chunk',
              source_url: null,
              anchor: 'Synthetic section',
              page_number: 1,
            },
          ],
          ticket_reference: 'IT-SYNTHETIC-1',
          ticket_status: 'open',
          handoff_status: 'not_required',
          next_step: 'Continue with the verified steps.',
        }),
      });
      return;
    }
    await route.continue();
  });

  const consoleErrors: string[] = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      consoleErrors.push(msg.text());
    }
  });

  await page.goto('/');

  await expect(page.getByRole('button', { name: 'Projects' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Your Library' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Explore' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Plugins' })).toHaveCount(0);
  await expect(page.getByLabel('Attach file')).toHaveCount(0);
  await expect(page.getByLabel(/Microphone/)).toHaveCount(0);

  await page.getByRole('button', { name: 'Search conversations' }).click();
  await page
    .getByRole('textbox', { name: 'Search conversations' })
    .fill('VPN');
  await expect(page.getByRole('button', { name: 'VPN issue' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Wi-Fi issue' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Search conversations' }).click();

  for (const vp of VIEWPORTS) {
    await page.setViewportSize({ width: vp.width, height: vp.height });

    const hasOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(hasOverflow, `${vp.name} horizontal overflow`).toBe(false);

    await expect(
      page.getByRole('heading', { name: 'Hello! How can I help you today?' }),
    ).toBeVisible();
    await expect(
      page.getByRole('button', { name: /Windows Support/i }),
    ).toBeVisible();
    await expect(
      page.getByRole('button', { name: /Network & Wi-Fi/i }),
    ).toBeVisible();
    await expect(
      page.getByRole('button', { name: /Hardware Support/i }),
    ).toBeVisible();
    await expect(
      page.getByRole('button', { name: /Software Support/i }),
    ).toBeVisible();

    const composerBox = await page.getByTestId('chat-composer').boundingBox();
    expect(composerBox).not.toBeNull();
    if (vp.width >= 1024) {
      expect(composerBox!.width).toBeLessThanOrEqual(722);
    }

    const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
    if (vp.isDesktop) {
      await expect(sidebar).toBeVisible();
      const sidebarBox = await sidebar.boundingBox();
      expect(sidebarBox).not.toBeNull();
      expect(Math.round(sidebarBox!.width)).toBe(250);
    } else {
      await expect(sidebar).toBeHidden();
    }
  }

  // Test desktop sidebar collapse/expand at 1366x768
  await page.setViewportSize({ width: 1366, height: 768 });
  const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
  await sidebar.getByRole('button', { name: 'Collapse sidebar' }).click();
  await expect
    .poll(async () => Math.round((await sidebar.boundingBox())!.width))
    .toBe(60);
  await sidebar.getByRole('button', { name: 'Expand sidebar' }).click();
  await expect
    .poll(async () => Math.round((await sidebar.boundingBox())!.width))
    .toBe(250);

  // Test mobile drawer at 375x812
  await page.setViewportSize({ width: 375, height: 812 });
  await page.getByRole('button', { name: 'Open navigation menu' }).click();
  await expect(
    page.getByRole('dialog', { name: 'Navigation drawer' }),
  ).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(
    page.getByRole('dialog', { name: 'Navigation drawer' }),
  ).toBeHidden();

  // Test theme toggle and secondary route /chat
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.getByRole('button', { name: 'Switch to light theme' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');

  await page.goto('/chat');
  await expect(
    page.getByRole('heading', { name: 'Hello! How can I help you today?' }),
  ).toBeVisible();

  // Test SpotlightCard hover + click populates composer, Shift+Enter, and Enter submit
  const windowsCard = page.getByRole('button', { name: /Windows Support/i });
  await windowsCard.hover();
  await windowsCard.click();

  const textarea = page.getByPlaceholder('How can I help you today?');
  await expect(textarea).toHaveValue('I need help troubleshooting a Windows issue: ');

  await textarea.fill('Explain **closures** in JS');
  await textarea.press('Shift+Enter');
  await textarea.type('Line two');
  await expect(
    page.getByRole('heading', { name: 'Hello! How can I help you today?' }),
  ).toBeVisible();
  await textarea.press('Enter');

  await expect(
    page.getByRole('heading', { name: 'Hello! How can I help you today?' }),
  ).toBeHidden();
  await expect(
    page
      .getByLabel('Conversation messages')
      .getByText('Synthetic backend answer about closures.'),
  ).toBeVisible();
  await expect(
    page.getByLabel('Conversation messages').getByText('Line two').last(),
  ).toBeVisible();
  await expect(page.getByText('Ticket: IT-SYNTHETIC-1')).toBeVisible();
  await expect(page.getByText('Status: open')).toBeVisible();
  await page
    .getByRole('button', { name: 'Verified source: Synthetic support guide' })
    .click();
  await expect(page.getByText('Verified synthetic citation content')).toBeVisible();

  expect(consoleErrors).toEqual([]);
});
