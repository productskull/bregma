/** Only web addresses become links; anything else stays plain text. */
export const safeUrl = (url: string) => (/^https?:/i.test(url) ? url : "");
