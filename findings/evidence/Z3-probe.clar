;; mirror of v0-8-market.clar process-debt-asset, first statement:
;;   (normalize (* debt-amount debt-price) debt-decimals false)
(define-constant MAX-LIQUIDATION-AMOUNT u340282366920938463463374607431768211455)

(define-read-only (sentinel-with-usdc-price)
  (* MAX-LIQUIDATION-AMOUNT u100000000))          ;; price with 8 decimals (~$1)

(define-read-only (bounded-with-usdc-price)
  (* u1000000000000000000000 u100000000))         ;; 1000 tokens, no cap needed
