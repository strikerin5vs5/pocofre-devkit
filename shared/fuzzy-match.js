export const DEFAULT_MAX_MATCH_RATIO = 0.5;

export function toHiragana(text) {
  return Array.from(text ?? '', (ch) => {
    const code = ch.charCodeAt(0);
    return code >= 0x30A1 && code <= 0x30F6
      ? String.fromCharCode(code - 0x60)
      : ch;
  }).join('');
}

export function normalizeKana(text) {
  return toHiragana(String(text ?? ''))
    .normalize('NFKC')
    .replace(/\s+/g, '')
    .replace(/[、。・,，．.!！？?]/g, '')
    .replace(/ゎ/g, 'わ')
    .replace(/[ぁ]/g, 'あ')
    .replace(/[ぃ]/g, 'い')
    .replace(/[ぅ]/g, 'う')
    .replace(/[ぇ]/g, 'え')
    .replace(/[ぉ]/g, 'お')
    .replace(/[ゃ]/g, 'や')
    .replace(/[ゅ]/g, 'ゆ')
    .replace(/[ょ]/g, 'よ');
}

function stripDakuten(ch) {
  const map = {
    が: 'か', ぎ: 'き', ぐ: 'く', げ: 'け', ご: 'こ',
    ざ: 'さ', じ: 'し', ず: 'す', ぜ: 'せ', ぞ: 'そ',
    だ: 'た', ぢ: 'ち', づ: 'つ', で: 'て', ど: 'と',
    ば: 'は', び: 'ひ', ぶ: 'ふ', べ: 'へ', ぼ: 'ほ',
    ぱ: 'は', ぴ: 'ひ', ぷ: 'ふ', ぺ: 'へ', ぽ: 'ほ',
  };
  return map[ch] ?? ch;
}

function substitutionCost(a, b) {
  if (a === b) return 0;
  if (stripDakuten(a) === stripDakuten(b)) return 0.5;
  return 1;
}

function insertionCost(ch) {
  return ch === 'っ' || ch === 'ー' ? 0.5 : 1;
}

function deletionCost(ch) {
  return ch === 'っ' || ch === 'ー' ? 0.5 : 1;
}

export function weightedDistance(a, b) {
  if (!a.length) return b.length;
  if (!b.length) return a.length;

  const dp = Array.from({ length: a.length + 1 }, () => Array(b.length + 1).fill(0));
  for (let i = 0; i <= a.length; i += 1) dp[i][0] = i;
  for (let j = 0; j <= b.length; j += 1) dp[0][j] = j;

  for (let i = 1; i <= a.length; i += 1) {
    const ca = a[i - 1];
    for (let j = 1; j <= b.length; j += 1) {
      const cb = b[j - 1];
      dp[i][j] = Math.min(
        dp[i - 1][j] + deletionCost(ca),
        dp[i][j - 1] + insertionCost(cb),
        dp[i - 1][j - 1] + substitutionCost(ca, cb),
      );
    }
  }

  return dp[a.length][b.length];
}

export function findBestMatch(rawInput, candidates, options = {}) {
  const { maxMatchRatio = DEFAULT_MAX_MATCH_RATIO } = options;
  const normalizedInput = normalizeKana(rawInput);
  if (!normalizedInput) return null;

  let bestMatch = null;
  let bestScore = Number.POSITIVE_INFINITY;

  candidates.forEach((candidate) => {
    const normalizedCandidate = normalizeKana(candidate.value);
    if (!normalizedCandidate) return;

    const score = weightedDistance(normalizedInput, normalizedCandidate) / Math.max(1, normalizedCandidate.length);
    if (score < bestScore) {
      bestMatch = {
        ...candidate,
        normalizedCandidate,
      };
      bestScore = score;
    }
  });

  if (!bestMatch || bestScore > maxMatchRatio) {
    return null;
  }

  return {
    ...bestMatch,
    normalizedInput,
    score: bestScore,
  };
}
