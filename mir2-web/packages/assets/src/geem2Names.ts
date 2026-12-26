// The GeeM2 GitHub repository keeps the file names of the original server, whose file system ignored letter case.
// Merchant.txt / Npcs.txt name the scripts in one case (9redmoon-D1002, 老人-3.txt) while the files use another
// (9redmoon-d1002.txt, 老人-3.TXT), and GitHub URLs are case-sensitive. These are the names to try, in order.

/** `dir/name.ext` -> the same path, then the file name in lower case, then with an upper-case extension. */
export function repoPathVariants(repoPath: string): string[] {
  const slash = repoPath.lastIndexOf('/');
  const dir = repoPath.slice(0, slash + 1);
  const file = repoPath.slice(slash + 1);
  const dot = file.lastIndexOf('.');
  const upperExt = dot > 0 ? file.slice(0, dot) + file.slice(dot).toUpperCase() : file;
  return [...new Set([file, file.toLowerCase(), upperExt, upperExt.toLowerCase().replace(/\.[^.]*$/, (e) => e.toUpperCase())])]
    .map((f) => dir + f);
}
