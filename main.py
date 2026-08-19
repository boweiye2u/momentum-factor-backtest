# region imports
from AlgorithmImports import *
# endregion

class MomentumFactorAlgorithm(QCAlgorithm):

    def initialize(self):
        self.set_start_date(2013, 1, 1)
        self.set_end_date(2024, 12, 31)
        self.set_cash(100000)

        self.universe_settings.resolution = Resolution.DAILY
        self.add_universe(self.coarse_filter)
        self.set_benchmark("SPY")

        self.last_universe_month = -1
        self.universe_symbols = []

        # Schedule monthly rebalance, one trading day after month start
        # so the universe has already updated for the month
        self.schedule.on(
            self.date_rules.month_start("SPY"),
            self.time_rules.after_market_open("SPY", 30),
            self.rebalance
        )

    def coarse_filter(self, coarse):
        # Only re-select universe once per month, not every day
        if self.time.month == self.last_universe_month:
            return Universe.UNCHANGED

        self.last_universe_month = self.time.month

        # Filter 1: must have fundamental data and price > $5
        # (excludes penny stocks / illiquid junk; used as a universe-quality
        # gate only, the signal itself never uses fundamental data)
        filtered = [c for c in coarse if c.has_fundamental_data and c.price > 5]

        # Filter 2: sort by dollar volume descending, take top 200
        # (dollar volume = price * volume, a liquidity proxy; capped at 200
        # both for liquidity quality and to stay within free-tier compute limits)
        sorted_by_dollar_volume = sorted(filtered, key=lambda c: c.dollar_volume, reverse=True)
        top_200 = sorted_by_dollar_volume[:200]

        self.universe_symbols = [c.symbol for c in top_200]
        return self.universe_symbols

    def on_securities_changed(self, changes):
        pass

    def rebalance(self):
        if len(self.universe_symbols) == 0:
            return

        # Pull 253 trading days (~12 months) of daily history for the whole universe
        history = self.history(self.universe_symbols, 253, Resolution.DAILY)

        if history.empty:
            self.log("History request returned empty, skipping this rebalance")
            return

        momentum_scores = {}

        for symbol in self.universe_symbols:
            if symbol not in history.index.get_level_values(0):
                continue

            prices = history.loc[symbol]['close']

            if len(prices) < 253:
                continue  # not enough history yet, skip this stock this month

            price_t_minus_12 = prices.iloc[0]     # ~12 months ago
            price_t_minus_1 = prices.iloc[-22]    # ~1 month ago (skip most recent ~21 trading days)

            if price_t_minus_12 <= 0:
                continue

            momentum_scores[symbol] = (price_t_minus_1 / price_t_minus_12) - 1

        if len(momentum_scores) < 10:
            self.log(f"Only {len(momentum_scores)} valid momentum scores, skipping rebalance")
            return

        # Rank descending, take top decile
        ranked = sorted(momentum_scores.items(), key=lambda x: x[1], reverse=True)
        decile_size = max(1, len(ranked) // 10)
        top_decile = [symbol for symbol, score in ranked[:decile_size]]

        self.log(f"{self.time} Rebalancing: {len(top_decile)} names in top decile out of {len(momentum_scores)} scored")

        # Liquidate anything not in the new top decile
        for holding in self.portfolio.values():
            if holding.invested and holding.symbol not in top_decile:
                security = self.securities[holding.symbol]
                if security.is_tradable:
                    self.liquidate(holding.symbol)

        # Equal-weight the top decile
        weight = 1.0 / len(top_decile)
        for symbol in top_decile:
            security = self.securities[symbol]
            if security.has_data and security.price > 0 and security.is_tradable:
                self.set_holdings(symbol, weight)

    def on_data(self, data: Slice):
        pass  # all trading logic is driven by the scheduled rebalance() above
