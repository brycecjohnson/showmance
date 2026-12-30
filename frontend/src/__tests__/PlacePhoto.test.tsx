import { render, screen, fireEvent } from '@testing-library/react';
import { PlacePhoto } from '../components/ui/PlacePhoto';

describe('PlacePhoto', () => {
  it('shows fallback SVG when the image fails to load', () => {
    render(<PlacePhoto src="/bad.jpg" alt="Broken photo" />);

    const img = screen.getByRole('img');
    fireEvent.error(img);

    // After error, the fallback SVG should render (no img element anymore)
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
    // The fallback container has the place-photo--fallback class
    const fallback = document.querySelector('.place-photo--fallback');
    expect(fallback).toBeInTheDocument();
  });

  it('resets loaded/errored state when src changes', () => {
    const { rerender } = render(
      <PlacePhoto src="/photo-a.jpg" alt="Photo A" />,
    );

    // Trigger error on first src
    const img = screen.getByRole('img');
    fireEvent.error(img);
    expect(screen.queryByRole('img')).not.toBeInTheDocument();

    // Change src — should reset to loading state (img visible again)
    rerender(<PlacePhoto src="/photo-b.jpg" alt="Photo B" />);

    const newImg = screen.getByRole('img');
    expect(newImg).toBeInTheDocument();
    expect(newImg).toHaveAttribute('src', '/photo-b.jpg');
  });
});
