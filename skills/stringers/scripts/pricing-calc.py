#!/usr/bin/env python3
"""Deterministic subscription pricing calculator (zero dependencies, Python 3 stdlib only).

Computes exact App Store / Google Play net proceeds (15% Small Business & 30% Standard),
real unit margin after variable AI/API cost, plan multiples, break-even conversion drop,
and major-market PPP localized App Store starting price tiers.

Examples:
    python3 pricing-calc.py --week 4.99 --month 9.99 --year 39.99 --lifetime 79.99 --api-cost-mo 0.35
    python3 pricing-calc.py --month 12.99 --year 59.99 --api-cost-mo 1.20 --json
    python3 pricing-calc.py --old-price 29.99 --new-price 39.99
"""
import argparse
import json
import math
import sys

# Major App Store markets: (code, label_zh, label_en, currency_symbol, fx_per_usd, ppp_factor, style)
# PPP factors reflect practical consumer subscription willingness-to-pay relative to US USD.
PPP_MARKETS = (
    ('US', '美国', 'United States', '$', 1.00, 1.00, 'dot99'),
    ('UK', '英国', 'United Kingdom', '£', 0.79, 1.00, 'dot99'),
    ('EU', '欧元区', 'Eurozone', '€', 0.92, 1.00, 'dot99'),
    ('CA', '加拿大', 'Canada', 'CA$', 1.38, 0.95, 'dot99'),
    ('AU', '澳大利亚', 'Australia', 'A$', 1.53, 0.98, 'dot99'),
    ('JP', '日本', 'Japan', '¥', 152.0, 0.85, 'jpy'),
    ('KR', '韩国', 'South Korea', '₩', 1380.0, 0.80, 'krw'),
    ('CN', '中国大陆', 'China', '¥', 7.25, 0.65, 'cny'),
    ('TW', '中国台湾', 'Taiwan', 'NT$', 32.0, 0.78, 'twd'),
    ('BR', '巴西', 'Brazil', 'R$', 5.60, 0.50, 'brl'),
    ('IN', '印度', 'India', '₹', 84.0, 0.35, 'inr'),
)


def snap_price(raw, style):
    """Snap a converted local currency value to a clean Apple App Store psychological price tier."""
    if raw <= 0:
        return 0.0
    if style == 'dot99':
        if raw < 1.5:
            return 0.99
        whole = max(1, round(raw))
        return round(whole - 0.01, 2)
    if style == 'jpy':
        if raw < 200:
            return float(max(100, round(raw / 50.0) * 50))
        if raw < 2000:
            return float(round(raw / 100.0) * 100)
        return float(round(raw / 500.0) * 500)
    if style == 'krw':
        if raw < 2000:
            return float(max(1100, round(raw / 100.0) * 100))
        thousands = max(2, round(raw / 1000.0))
        return float(thousands * 1000 - 100) if thousands <= 15 else float(round(thousands / 5.0) * 5000 - 100)
    if style == 'cny':
        # Chinese App Store tiers commonly end in 8 (6, 8, 12, 18, 28, 38, 48, 68, 98, 128, 168, 198, 248, 298, 348...)
        tiers = [6, 8, 12, 18, 25, 28, 30, 38, 40, 48, 50, 68, 78, 88, 98, 118, 128, 148, 168, 198,
                 218, 248, 268, 298, 328, 348, 388, 398, 448, 498, 598, 698, 798, 998, 1298, 1998]
        return float(min(tiers, key=lambda t: abs(t - raw)))
    if style == 'twd':
        if raw < 100:
            return float(max(30, round(raw / 10.0) * 10))
        hundreds = max(1, round(raw / 100.0))
        return float(hundreds * 100 - 10)
    if style == 'brl':
        if raw < 10:
            return round(max(4.90, round(raw) - 0.10), 2)
        step = 5 if raw < 50 else 10
        base = max(step, round(raw / step) * step)
        return round(base - 0.10, 2)
    if style == 'inr':
        if raw < 200:
            return float(max(49, round(raw / 50.0) * 50 - 1))
        step = 100 if raw < 1000 else 500
        base = max(step, round(raw / step) * step)
        return float(base - 1)
    return round(raw, 2)


def format_local(amount, symbol, style):
    if style in ('dot99', 'brl'):
        return '%s%.2f' % (symbol, amount)
    return '%s%s' % (symbol, format(int(round(amount)), ','))


def ppp_table(usd_price):
    rows = []
    for code, zh, en, sym, fx, ppp, style in PPP_MARKETS:
        val = usd_price if code == 'US' else snap_price(usd_price * fx * ppp, style)
        usd_equiv = val / fx if fx else usd_price
        rows.append({
            'code': code,
            'name_zh': zh,
            'name_en': en,
            'currency': sym,
            'price': val,
            'formatted': format_local(val, sym, style),
            'usd_equiv': round(usd_equiv, 2),
            'ppp_pct_of_us': round((usd_equiv / usd_price) * 100, 1) if usd_price else 100.0,
        })
    return rows


def analyze_plan(period, price, api_cost_mo, primary_cut, lifetime_months):
    months = {'week': 7.0 / 30.0, 'month': 1.0, 'quarter': 3.0, 'year': 12.0, 'lifetime': float(lifetime_months)}[period]
    var_cost = round(api_cost_mo * months, 2)
    net_15 = round(price * 0.85, 2)
    net_30 = round(price * 0.70, 2)
    net_primary = round(price * (1.0 - primary_cut), 2)
    margin_15 = round(net_15 - var_cost, 2)
    margin_30 = round(net_30 - var_cost, 2)
    margin_primary = round(net_primary - var_cost, 2)
    margin_pct_15 = round((margin_15 / price) * 100, 1) if price else 0.0
    margin_pct_30 = round((margin_30 / price) * 100, 1) if price else 0.0
    margin_pct_primary = round((margin_primary / price) * 100, 1) if price else 0.0
    eff_monthly = round(price / months, 2) if months else price

    warnings = []
    if api_cost_mo > 0:
        if margin_primary <= 0:
            warnings.append('NEGATIVE_MARGIN: variable cost ($%.2f) exceeds net proceeds ($%.2f)' % (var_cost, net_primary))
        elif var_cost / max(net_primary, 0.01) > 0.35:
            warnings.append('HIGH_API_COST_SHARE: variable cost eats %.0f%% of net proceeds' % (100 * var_cost / net_primary))
        if period == 'lifetime' and api_cost_mo >= 0.25:
            payback_months = round(net_primary / api_cost_mo, 1)
            warnings.append('LIFETIME_AI_CAP: net proceeds cover %.1f months of API cost; cap heavy usage or skip lifetime' % payback_months)

    return {
        'period': period,
        'price_usd': round(price, 2),
        'effective_monthly_usd': eff_monthly,
        'assumed_months': round(months, 2),
        'variable_cost_usd': var_cost,
        'net_15_usd': net_15,
        'net_30_usd': net_30,
        'net_primary_usd': net_primary,
        'margin_15_usd': margin_15,
        'margin_15_pct': margin_pct_15,
        'margin_30_usd': margin_30,
        'margin_30_pct': margin_pct_30,
        'margin_primary_usd': margin_primary,
        'margin_primary_pct': margin_pct_primary,
        'warnings': warnings,
        'ppp': ppp_table(price),
    }


def compute(args):
    plans = {}
    for period in ('week', 'month', 'quarter', 'year', 'lifetime'):
        val = getattr(args, period)
        if val is not None and val > 0:
            plans[period] = analyze_plan(period, val, args.api_cost_mo, args.cut, args.lifetime_months)

    multiples = {}
    if 'year' in plans and 'month' in plans:
        mult = plans['year']['price_usd'] / plans['month']['price_usd']
        save_pct = (1.0 - plans['year']['price_usd'] / (plans['month']['price_usd'] * 12.0)) * 100.0
        multiples['year_over_month'] = round(mult, 2)
        multiples['year_save_vs_monthly_pct'] = round(save_pct, 1)
    if 'year' in plans and 'week' in plans:
        mult = plans['year']['price_usd'] / plans['week']['price_usd']
        save_pct = (1.0 - plans['year']['price_usd'] / (plans['week']['price_usd'] * 52.0)) * 100.0
        multiples['year_over_week'] = round(mult, 2)
        multiples['year_save_vs_weekly_pct'] = round(save_pct, 1)
    if 'month' in plans and 'week' in plans:
        multiples['month_over_week'] = round(plans['month']['price_usd'] / plans['week']['price_usd'], 2)
    if 'lifetime' in plans and 'year' in plans:
        multiples['lifetime_over_year'] = round(plans['lifetime']['price_usd'] / plans['year']['price_usd'], 2)

    breakeven = None
    if args.old_price and args.new_price and args.old_price > 0 and args.new_price > 0:
        old_m = args.old_price * (1.0 - args.cut) - args.api_cost_mo
        new_m = args.new_price * (1.0 - args.cut) - args.api_cost_mo
        if old_m > 0 and new_m > 0:
            # Needed conversion ratio = old_m / new_m
            ratio = old_m / new_m
            breakeven = {
                'old_price_usd': round(args.old_price, 2),
                'new_price_usd': round(args.new_price, 2),
                'price_change_pct': round((args.new_price / args.old_price - 1.0) * 100.0, 1),
                'old_unit_margin_usd': round(old_m, 2),
                'new_unit_margin_usd': round(new_m, 2),
                'conversion_change_to_breakeven_pct': round((ratio - 1.0) * 100.0, 1),
            }

    return {
        'inputs': {
            'store_cut': args.cut,
            'api_cost_per_active_user_mo_usd': args.api_cost_mo,
            'lifetime_amortize_months': args.lifetime_months,
        },
        'plans': plans,
        'multiples': multiples,
        'breakeven': breakeven,
    }


def print_human(res):
    inp = res['inputs']
    cut_pct = int(round(inp['store_cut'] * 100))
    print('Store cut: %d%% primary (also showing 15%% Small Business / 30%% Standard) | Variable AI/API cost: $%.2f/active user/mo' % (
        cut_pct, inp['api_cost_per_active_user_mo_usd']))
    if res['plans']:
        print('\n--- Unit Economics ---')
        for p, d in res['plans'].items():
            print('%-8s  $%6.2f  (eff $%.2f/mo) | 15%% net $%6.2f -> margin $%6.2f (%4.1f%%) | 30%% net $%6.2f -> margin $%6.2f (%4.1f%%) | var cost $%.2f' % (
                p, d['price_usd'], d['effective_monthly_usd'],
                d['net_15_usd'], d['margin_15_usd'], d['margin_15_pct'],
                d['net_30_usd'], d['margin_30_usd'], d['margin_30_pct'], d['variable_cost_usd']))
            for w in d['warnings']:
                print('   [!] %s' % w)
    if res['multiples']:
        print('\n--- Ladder Multiples ---')
        m = res['multiples']
        if 'year_over_month' in m:
            print('  Annual / Monthly : %.2fx (save %.1f%% vs 12 months)' % (m['year_over_month'], m['year_save_vs_monthly_pct']))
        if 'year_over_week' in m:
            print('  Annual / Weekly  : %.2fx (save %.1f%% vs 52 weeks)' % (m['year_over_week'], m['year_save_vs_weekly_pct']))
        if 'month_over_week' in m:
            print('  Monthly / Weekly : %.2fx' % m['month_over_week'])
        if 'lifetime_over_year' in m:
            print('  Lifetime / Annual: %.2fx' % m['lifetime_over_year'])
    if res['breakeven']:
        b = res['breakeven']
        print('\n--- Price Change Break-Even ---')
        direction = 'can lose up to %.1f%% of buyers' % abs(b['conversion_change_to_breakeven_pct']) if b['conversion_change_to_breakeven_pct'] < 0 else 'needs +%.1f%% more buyers' % b['conversion_change_to_breakeven_pct']
        print('  $%.2f -> $%.2f (%+.1f%%): unit margin $%.2f -> $%.2f -> %s to break even' % (
            b['old_price_usd'], b['new_price_usd'], b['price_change_pct'],
            b['old_unit_margin_usd'], b['new_unit_margin_usd'], direction))
    if res['plans']:
        print('\n--- PPP Localized Starting Tiers (adjust in App Store Connect) ---')
        for p, d in res['plans'].items():
            line = ' · '.join('%s %s' % (m['code'], m['formatted']) for m in d['ppp'][:8])
            line2 = ' · '.join('%s %s' % (m['code'], m['formatted']) for m in d['ppp'][8:])
            print('  %-8s: %s' % (p, line))
            if line2:
                print('            %s' % line2)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--week', type=float, help='Weekly US USD price')
    ap.add_argument('--month', type=float, help='Monthly US USD price')
    ap.add_argument('--quarter', type=float, help='Quarterly US USD price')
    ap.add_argument('--year', type=float, help='Annual US USD price')
    ap.add_argument('--lifetime', type=float, help='Lifetime US USD price')
    ap.add_argument('--api-cost-mo', type=float, default=0.0, help='Variable AI/API/server cost per active paid user per month (USD)')
    ap.add_argument('--cut', type=float, default=0.15, help='Primary App Store / Play cut (default 0.15 for Small Business, or 0.30)')
    ap.add_argument('--lifetime-months', type=float, default=18.0, help='Amortization horizon for lifetime variable cost (default 18 months)')
    ap.add_argument('--old-price', type=float, help='Old monthly/unit price for break-even calculation')
    ap.add_argument('--new-price', type=float, help='New monthly/unit price for break-even calculation')
    ap.add_argument('--json', action='store_true', help='Print machine-readable JSON')
    args = ap.parse_args(argv)

    if not any(getattr(args, p) for p in ('week', 'month', 'quarter', 'year', 'lifetime')) and not (args.old_price and args.new_price):
        ap.error('Provide at least one plan price (--week/--month/--year/--lifetime) or --old-price and --new-price.')

    res = compute(args)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print_human(res)
    return 0


if __name__ == '__main__':
    sys.exit(main())
