/// <reference types="node" />
import { readFileSync } from 'node:fs';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { LocationSetup } from '../components/onboarding/LocationSetup';

const saved = { lat: 30.2672, lng: -97.7431, label: 'Downtown Austin, TX' };
const addressBox = () => screen.getByPlaceholderText(/enter an address/i);

describe('LocationSetup', () => {
  it('Continue accepts a typed address without pressing Set', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<LocationSetup onSubmit={onSubmit} />);

    const button = screen.getByRole('button', { name: 'Continue' });
    expect(button).toBeDisabled();
    await user.type(addressBox(), '  12 Main St ');
    await user.click(button);

    expect(onSubmit).toHaveBeenCalledWith({ address: '12 Main St', radius_m: 8047 });
  });

  it('a newly typed address replaces the saved location', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<LocationSetup initialLocation={saved} onSubmit={onSubmit} />);
    expect(screen.getByText(saved.label)).toBeInTheDocument();

    await user.type(addressBox(), 'Denver');
    // The old location is no longer what Continue would save
    expect(screen.queryByText(saved.label)).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Continue' }));

    expect(onSubmit).toHaveBeenCalledWith({ address: 'Denver', radius_m: 8047 });
  });

  it('Set still confirms the address on screen', async () => {
    const user = userEvent.setup();
    render(<LocationSetup onSubmit={vi.fn()} />);
    await user.type(addressBox(), 'Denver');
    await user.click(screen.getByRole('button', { name: 'Set' }));
    expect(screen.getByText('Denver')).toBeInTheDocument();

    // Clearing the box keeps the confirmed address
    await user.clear(addressBox());
    expect(screen.getByText('Denver')).toBeInTheDocument();
  });

  it('a radius-only edit keeps the saved location', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<LocationSetup initialLocation={saved} onSubmit={onSubmit} />);
    await user.click(screen.getByRole('button', { name: '3 mi' }));
    await user.click(screen.getByRole('button', { name: 'Continue' }));
    expect(onSubmit).toHaveBeenCalledWith({ ...saved, radius_m: 4828 });
  });

  // jsdom has no layout, so guard the rule that keeps Set on narrow screens
  it('lets the address box shrink', () => {
    const css = readFileSync('src/components/onboarding/LocationSetup.css', 'utf8');
    const rule = css.match(/\.location-setup__input \{[^}]*\}/)?.[0];
    expect(rule).toMatch(/min-width: 0;/);
  });
});
