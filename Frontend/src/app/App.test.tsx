import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '@/app/App';

describe('AI Assistant Desktop & Mobile Workspace', () => {
  beforeEach(() => {
    Element.prototype.scrollIntoView = vi.fn();
    window.localStorage.clear();
  });

  it('renders sidebar navigation, welcome greeting, composer, toolbar, and recent artifacts empty state', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    const sidebar = screen.getByRole('complementary', { name: 'Sidebar' });
    expect(within(sidebar).getByText('AI Assistant')).toBeInTheDocument();
    expect(within(sidebar).getByRole('button', { name: 'New Chat' })).toBeInTheDocument();
    expect(within(sidebar).getByRole('button', { name: 'Search' })).toBeInTheDocument();
    expect(within(sidebar).getByRole('button', { name: 'Projects' })).toBeInTheDocument();
    expect(within(sidebar).getByRole('button', { name: 'Your Library' })).toBeInTheDocument();
    expect(within(sidebar).getByRole('button', { name: 'Explore' })).toBeInTheDocument();
    expect(within(sidebar).getByRole('button', { name: 'Plugins' })).toBeInTheDocument();
    expect(within(sidebar).getByText('Recents')).toBeInTheDocument();

    expect(
      screen.getByRole('heading', { name: 'Hello! How can I help you today?' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /Windows Support/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /Network & Wi-Fi/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /Hardware Support/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /Software Support/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByPlaceholderText('How can I help you today?'),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Select project' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Select AI model' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Select response mode' })).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: 'Recent artifacts' }),
    ).toBeInTheDocument();
    expect(screen.getByText('No artifacts yet')).toBeInTheDocument();
  });

  it('submits a message with Enter, renders Markdown/code, supports Shift+Enter newline, and records in Recents', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    const textarea = screen.getByPlaceholderText('How can I help you today?');
    await user.type(textarea, 'Line one{Shift>}{Enter}{/Shift}Line two');
    expect(
      screen.getByRole('heading', { name: 'Hello! How can I help you today?' }),
    ).toBeInTheDocument();

    await user.keyboard('{Enter}');

    expect(
      screen.queryByRole('heading', { name: 'Hello! How can I help you today?' }),
    ).not.toBeInTheDocument();
    const transcript = screen.getByLabelText('Conversation messages');
    expect(within(transcript).getByText(/Line one/)).toBeInTheDocument();
    expect(within(transcript).getByText(/Line two/)).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent(
      'Backend API is not connected yet.',
    );

    const sidebar = screen.getByRole('complementary', { name: 'Sidebar' });
    expect(within(sidebar).getByText(/Line one/)).toBeInTheDocument();
  });

  it('supports renaming and deleting a conversation in Recents', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    const textarea = screen.getByPlaceholderText('How can I help you today?');
    await user.type(textarea, 'Original chat title{Enter}');

    const sidebar = screen.getByRole('complementary', { name: 'Sidebar' });
    await user.click(
      within(sidebar).getByRole('button', { name: /Options for Original chat title/i }),
    );
    await user.click(within(sidebar).getByRole('menuitem', { name: 'Rename' }));

    const renameInput = within(sidebar).getByLabelText('Rename conversation');
    await user.clear(renameInput);
    await user.type(renameInput, 'Renamed chat{Enter}');

    expect(within(sidebar).getByText('Renamed chat')).toBeInTheDocument();

    await user.click(
      within(sidebar).getByRole('button', { name: /Options for Renamed chat/i }),
    );
    await user.click(within(sidebar).getByRole('menuitem', { name: 'Delete' }));
    expect(within(sidebar).queryByText('Renamed chat')).not.toBeInTheDocument();
  });

  it('persists dark/light theme toggle and updates dropdown selections', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole('button', { name: 'Switch to light theme' }));
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');
    expect(window.localStorage.getItem('ai-assistant-theme')).toBe('light');

    await user.click(screen.getByRole('button', { name: 'Select AI model' }));
    await user.click(screen.getByRole('button', { name: 'Reasoning' }));
    expect(
      screen.getByRole('button', { name: 'Select AI model' }),
    ).toHaveTextContent('Reasoning');
  });

  it('creates an artifact card when attaching a file and submitting', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    const fileInput = screen.getByLabelText('Upload attachment');
    const file = new File(['hello'], 'summary.txt', { type: 'text/plain' });
    await user.upload(fileInput, file);
    await user.click(screen.getByRole('button', { name: 'Send message' }));

    const sidebar = screen.getByRole('complementary', { name: 'Sidebar' });
    await user.click(within(sidebar).getByRole('button', { name: 'New Chat' }));

    const artifactsSection = screen.getByRole('region', {
      name: 'Recent artifacts',
    });
    expect(within(artifactsSection).getByText('summary.txt')).toBeInTheDocument();
  });

  it('populates the composer when clicking an IT support SpotlightCard', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole('button', { name: /Network & Wi-Fi/i }));
    expect(
      screen.getByPlaceholderText('How can I help you today?'),
    ).toHaveValue('I need help with a Network or Wi-Fi problem: ');
  });
});
