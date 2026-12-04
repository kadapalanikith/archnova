/** Client-side checks that mirror the API's account rules (the API decides). */
export function emailError(email: string): string | undefined {
  const e = email.trim();
  if (!e) return "Enter your email address.";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e) || e.length > 254) return "Enter a valid email address.";
  return undefined;
}

export function newPasswordError(password: string): string | undefined {
  if (!password) return "Choose a password.";
  if (password.length < 10) return "Use at least 10 characters.";
  if (password.length > 128) return "Use at most 128 characters.";
  if (!password.trim()) return "A password cannot be only spaces.";
  if (new Set(password).size < 4) return "Use at least 4 different characters.";
  return undefined;
}

export function nameError(name: string): string | undefined {
  const n = name.trim();
  if (!n) return "Enter your name.";
  if (n.length > 80) return "Use at most 80 characters.";
  return undefined;
}
