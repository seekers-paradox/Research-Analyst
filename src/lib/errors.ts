/** An error that retrying will not fix (bad configuration, 404, auth). */
export class PermanentError extends Error {
  override name = "PermanentError";
}
