import React from 'react';
import { StyleSheet, Text, TextStyle } from 'react-native';
import { colors } from '../theme/tokens';

interface MathTextProps {
  latex: string;
  style?: TextStyle;
}

const SUPERSCRIPTS: Record<string, string> = {
  '0': '⁰',
  '1': '¹',
  '2': '²',
  '3': '³',
  '4': '⁴',
  '5': '⁵',
  '6': '⁶',
  '7': '⁷',
  '8': '⁸',
  '9': '⁹',
  '+': '⁺',
  '-': '⁻',
  n: 'ⁿ',
};

function formatLatexForNative(input: string): string {
  return input
    .replace(/\$/g, '')
    .replace(/\\\(|\\\)/g, '')
    .replace(/\\\\/g, '\n')
    .replace(/\\frac\{([^}]+)\}\{([^}]+)\}/g, '($1)/($2)')
    .replace(/\\times/g, '×')
    .replace(/\\div/g, '÷')
    .replace(/\\Rightarrow|\\implies/g, '⇒')
    .replace(/\\rightarrow|\\to/g, '→')
    .replace(/\\pmod\s*\{?([^}\s]+)\}?/g, ' (mod $1)')
    .replace(/\\bmod/g, 'mod')
    .replace(/\\equiv/g, '≡')
    .replace(/\\lfloor/g, '⌊')
    .replace(/\\rfloor/g, '⌋')
    .replace(/\\text\{([^}]+)\}/g, '$1')
    .replace(/\\%/g, '%')
    .replace(/\^\{?([0-9+\-n]+)\}?/g, (_, exp: string) =>
      exp
        .split('')
        .map((ch) => SUPERSCRIPTS[ch] ?? ch)
        .join('')
    )
    .replace(/[ \t]+/g, ' ')
    .trim();
}

/**
 * Lightweight native math renderer avoiding heavy WebViews on low-end Android devices
 * (Section 2.1). Swap internals with KaTeX WebView for complex matrices/integrals if needed.
 */
export function MathText({ latex, style }: MathTextProps) {
  return <Text style={[styles.base, style]}>{formatLatexForNative(latex)}</Text>;
}

const styles = StyleSheet.create({
  base: {
    color: colors.text,
    fontSize: 16,
    lineHeight: 24,
  },
});
