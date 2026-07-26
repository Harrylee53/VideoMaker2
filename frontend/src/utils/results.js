export const getResultsUrl = (sourceFolder, filename) => {
  if (!filename) return '';
  const segments = [sourceFolder, filename]
    .filter(Boolean)
    .flatMap((value) => String(value).split(/[\\/]+/))
    .filter((segment) => segment && segment !== '.' && segment !== '..')
    .map(encodeURIComponent);
  return `/results/${segments.join('/')}`;
};
