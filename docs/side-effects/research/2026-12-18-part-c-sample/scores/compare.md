### OnSIDES, as scored (9 sample labels, pooled recall / precision)

| arm | measure | A | B | C | C − A (R / P) | result |
|---|---|---|---|---|---|---|
| full union | string | 0.8385 / 0.8824 | 0.8398 / 0.8826 | 0.8447 / 0.8965 | +0.0062 / +0.0140 | PASS |
| full union | concept | 0.8708 / 0.9095 | 0.8720 / 0.9096 | 0.8646 / 0.9169 | -0.0062 / +0.0074 | FAIL |
| full union_reactions | string | 0.7466 / 0.8882 | 0.7453 / 0.8880 | 0.7317 / 0.9017 | -0.0149 / +0.0135 | FAIL |
| full union_reactions | concept | 0.7727 / 0.9158 | 0.7714 / 0.9156 | 0.7441 / 0.9192 | -0.0286 / +0.0034 | FAIL |
| full majority | string | 0.8335 / 0.8976 | 0.8335 / 0.8976 | 0.8161 / 0.9084 | -0.0174 / +0.0108 | FAIL |
| full majority | concept | 0.8658 / 0.9239 | 0.8658 / 0.9239 | 0.8373 / 0.9270 | -0.0286 / +0.0031 | FAIL |
| default union | string | 0.7652 / 0.8785 | 0.7553 / 0.8772 | 0.5938 / 0.9018 | -0.1714 / +0.0232 | FAIL |
| default union | concept | 0.7963 / 0.9081 | 0.7863 / 0.9072 | 0.6062 / 0.9194 | -0.1901 / +0.0113 | FAIL |
| default union_reactions | string | 0.6981 / 0.8882 | 0.6870 / 0.8867 | 0.5205 / 0.9136 | -0.1776 / +0.0255 | FAIL |
| default union_reactions | concept | 0.7230 / 0.9178 | 0.7118 / 0.9167 | 0.5267 / 0.9250 | -0.1963 / +0.0072 | FAIL |
| default majority | string | 0.7602 / 0.8951 | 0.7503 / 0.8940 | 0.5876 / 0.9209 | -0.1727 / +0.0258 | FAIL |
| default majority | concept | 0.7913 / 0.9240 | 0.7814 / 0.9232 | 0.6000 / 0.9351 | -0.1913 / +0.0111 | FAIL |

### OnSIDES, comparator-only rows dropped (D58) (9 sample labels, pooled recall / precision)

| arm | measure | A | B | C | C − A (R / P) | result |
|---|---|---|---|---|---|---|
| full union | string | 0.8385 / 0.8836 | 0.8398 / 0.8838 | 0.8398 / 0.8996 | +0.0012 / +0.0160 | PASS |
| full union | concept | 0.8708 / 0.9107 | 0.8720 / 0.9108 | 0.8584 / 0.9188 | -0.0124 / +0.0082 | FAIL |
| full union_reactions | string | 0.7466 / 0.8896 | 0.7453 / 0.8894 | 0.7267 / 0.9026 | -0.0199 / +0.0130 | FAIL |
| full union_reactions | concept | 0.7727 / 0.9172 | 0.7714 / 0.9171 | 0.7391 / 0.9201 | -0.0335 / +0.0029 | FAIL |
| full majority | string | 0.8335 / 0.8989 | 0.8335 / 0.8989 | 0.8112 / 0.9118 | -0.0224 / +0.0130 | FAIL |
| full majority | concept | 0.8658 / 0.9252 | 0.8658 / 0.9252 | 0.8311 / 0.9292 | -0.0348 / +0.0040 | FAIL |
| default union | string | 0.7652 / 0.8785 | 0.7553 / 0.8772 | 0.5888 / 0.9046 | -0.1764 / +0.0261 | FAIL |
| default union | concept | 0.7963 / 0.9081 | 0.7863 / 0.9072 | 0.6000 / 0.9205 | -0.1963 / +0.0123 | FAIL |
| default union_reactions | string | 0.6981 / 0.8882 | 0.6870 / 0.8867 | 0.5155 / 0.9128 | -0.1826 / +0.0247 | FAIL |
| default union_reactions | concept | 0.7230 / 0.9178 | 0.7118 / 0.9167 | 0.5217 / 0.9243 | -0.2012 / +0.0065 | FAIL |
| default majority | string | 0.7602 / 0.8951 | 0.7503 / 0.8940 | 0.5826 / 0.9240 | -0.1776 / +0.0289 | FAIL |
| default majority | concept | 0.7913 / 0.9240 | 0.7814 / 0.9232 | 0.5938 / 0.9363 | -0.1975 / +0.0123 | FAIL |

### Gold, as scored (8 authorised gold labels, pooled recall / precision)

| arm | measure | A | B | C | C − A (R / P) | result |
|---|---|---|---|---|---|---|
| full arm, union | events | 0.8576 / 0.7731 | 0.8576 / 0.7731 | 0.8841 / 0.7355 | +0.0265 / -0.0376 | FAIL |
| full arm, union | category | 0.8967 / 0.7176 | 0.8967 / 0.7176 | 0.6901 / 0.6692 | -0.2066 / -0.0484 | FAIL |
| full arm, union | percent | 0.9020 / 0.9350 | 0.9098 / 0.9280 | 0.8588 / 0.8622 | -0.0431 / -0.0728 | FAIL |
| full arm, reactions only | events | 0.8245 / 0.8455 | 0.8245 / 0.8455 | 0.8444 / 0.8571 | +0.0199 / +0.0116 | PASS |
| full arm, reactions only | category | 0.8967 / 0.7407 | 0.8967 / 0.7407 | 0.6901 / 0.6847 | -0.2066 / -0.0560 | FAIL |
| full arm, reactions only | percent | 0.8902 / 0.9498 | 0.8941 / 0.9461 | 0.8392 / 0.8917 | -0.0510 / -0.0581 | FAIL |
| default arm, union | events | 0.7914 / 0.7673 | 0.7914 / 0.7673 | 0.8262 / 0.7274 | +0.0348 / -0.0398 | FAIL |
| default arm, union | category | 0.8558 / 0.7115 | 0.8558 / 0.7115 | 0.6608 / 0.6713 | -0.1949 / -0.0402 | FAIL |
| default arm, union | percent | 0.9020 / 0.9350 | 0.9098 / 0.9280 | 0.8588 / 0.8622 | -0.0431 / -0.0728 | FAIL |
| default arm, reactions only | events | 0.7632 / 0.8459 | 0.7632 / 0.8459 | 0.7914 / 0.8566 | +0.0281 / +0.0108 | PASS |
| default arm, reactions only | category | 0.8558 / 0.7329 | 0.8558 / 0.7329 | 0.6608 / 0.6848 | -0.1949 / -0.0480 | FAIL |
| default arm, reactions only | percent | 0.8902 / 0.9498 | 0.8941 / 0.9461 | 0.8392 / 0.8917 | -0.0510 / -0.0581 | FAIL |

### Gold, isComparator contexts dropped (D58) (8 authorised gold labels, pooled recall / precision)

| arm | measure | A | B | C | C − A (R / P) | result |
|---|---|---|---|---|---|---|
| full arm, union | events | 0.8576 / 0.7731 | 0.8576 / 0.7731 | 0.8841 / 0.7355 | +0.0265 / -0.0376 | FAIL |
| full arm, union | category | 0.8967 / 0.7176 | 0.8967 / 0.7176 | 0.6901 / 0.6692 | -0.2066 / -0.0484 | FAIL |
| full arm, union | percent | 0.7176 / 0.9531 | 0.7216 / 0.9534 | 0.7255 / 0.8852 | +0.0078 / -0.0680 | FAIL |
| full arm, reactions only | events | 0.8245 / 0.8455 | 0.8245 / 0.8455 | 0.8444 / 0.8571 | +0.0199 / +0.0116 | PASS |
| full arm, reactions only | category | 0.8967 / 0.7407 | 0.8967 / 0.7407 | 0.6901 / 0.6847 | -0.2066 / -0.0560 | FAIL |
| full arm, reactions only | percent | 0.7098 / 0.9628 | 0.7137 / 0.9630 | 0.7137 / 0.9100 | +0.0039 / -0.0528 | FAIL |
| default arm, union | events | 0.7914 / 0.7673 | 0.7914 / 0.7673 | 0.8262 / 0.7274 | +0.0348 / -0.0398 | FAIL |
| default arm, union | category | 0.8558 / 0.7115 | 0.8558 / 0.7115 | 0.6608 / 0.6713 | -0.1949 / -0.0402 | FAIL |
| default arm, union | percent | 0.7176 / 0.9531 | 0.7216 / 0.9534 | 0.7255 / 0.8852 | +0.0078 / -0.0680 | FAIL |
| default arm, reactions only | events | 0.7632 / 0.8459 | 0.7632 / 0.8459 | 0.7914 / 0.8566 | +0.0281 / +0.0108 | PASS |
| default arm, reactions only | category | 0.8558 / 0.7329 | 0.8558 / 0.7329 | 0.6608 / 0.6848 | -0.1949 / -0.0480 | FAIL |
| default arm, reactions only | percent | 0.7098 / 0.9628 | 0.7137 / 0.9630 | 0.7137 / 0.9100 | +0.0039 / -0.0528 | FAIL |

