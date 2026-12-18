// What the tests of a list of the panel on a phone share: past the 100 rows one read of the server holds, the end of
// the scroll follows another live window instead of paging.

/** The live windows of a list grown on a phone to 150 rows: the first 100, then 50 from the 100th. */
export const WINDOWS_TO_150 = [
  { limit: 100, offset: 0 },
  { limit: 50, offset: 100 },
];
