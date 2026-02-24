export function formatCents(cents: number): string {
  return `$${(cents / 100).toFixed(2)}`;
}

export function formatDate(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export function formatDateTime(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

export function formatCardInfo(brand?: string, lastFour?: string): string {
  if (!brand && !lastFour) return 'Card';
  if (brand && lastFour) return `${brand} ••••${lastFour}`;
  if (lastFour) return `••••${lastFour}`;
  return brand || 'Card';
}
