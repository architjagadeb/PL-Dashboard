const WORDS: Record<string, string> = {
  invalid_credentials: 'That email and password do not match.',
  email_not_confirmed: 'Confirm your email address first: look for our message in your inbox.',
  otp_expired: 'That code or link is wrong or has run out. Ask for a new one.',
  over_email_send_rate_limit: 'Too many emails have been sent. Wait a few minutes, then try again.',
  over_request_rate_limit: 'Too many attempts. Wait a few minutes, then try again.',
  weak_password: 'Choose a longer or less common password.',
  same_password: 'That is already your password.',
  captcha_failed: 'The check that you are human did not pass. Try again.',
  email_address_invalid: 'That email address cannot be used.',
  signup_disabled: 'New accounts are closed at the moment.',
  access_denied: 'Sign-in was cancelled.',
}

/** A sign-in failure in plain words. The service's own message is never shown. */
export function signInProblem(error: unknown): string {
  const code = typeof error === 'string' ? error : (error as { code?: string } | null)?.code
  return (code && WORDS[code]) || 'Sign-in did not work. Try again in a moment.'
}
