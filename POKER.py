import random
import itertools
from collections import Counter

# --- 定数／デッキ ---
RANKS = "23456789TJQKA"
SUITS = "♠♥♦♣"
FULL_DECK = [r + s for r in RANKS for s in SUITS]
RANK_TO_VALUE = {r: i for i, r in enumerate(RANKS, start=2)}

MC_TRIALS = 400  # CPU勝率推定のモンテカルロ試行回数
START_CHIPS = 1000
RAISE_AMOUNT = 100  # レイズ時の固定額

# --- 役判定ユーティリティ（前回と同じ） ---
def is_straight(values):
    vset = set(values)
    if 14 in vset:
        vset.add(1)  # Aを1としても使う
    for top in range(14, 4, -1):
        if set(range(top, top-5, -1)).issubset(vset):
            return True, top
    return False, None

def hand_rank_5(cards):
    vals = [RANK_TO_VALUE[c[0]] for c in cards]
    suits = [c[1] for c in cards]
    vals_desc = sorted(vals, reverse=True)
    counts = Counter(vals)
    counts_sorted = sorted(counts.items(), key=lambda x: (-x[1], -x[0]))
    ordered_by_count = []
    for v, cnt in counts_sorted:
        ordered_by_count.extend([v] * cnt)

    is_flush = len(set(suits)) == 1
    straight, top_straight = is_straight(vals)

    if straight and is_flush:
        return (8, (top_straight,))
    if counts_sorted[0][1] == 4:
        quad = counts_sorted[0][0]
        kicker = counts_sorted[1][0]
        return (7, (quad, kicker))
    if counts_sorted[0][1] == 3 and len(counts_sorted) > 1 and counts_sorted[1][1] >= 2:
        return (6, (counts_sorted[0][0], counts_sorted[1][0]))
    if is_flush:
        return (5, tuple(vals_desc))
    if straight:
        return (4, (top_straight,))
    if counts_sorted[0][1] == 3:
        triple = counts_sorted[0][0]
        kickers = [v for v in vals_desc if v != triple]
        return (3, (triple,) + tuple(kickers))
    if counts_sorted[0][1] == 2 and counts_sorted[1][1] == 2:
        pair_vals = sorted([counts_sorted[0][0], counts_sorted[1][0]], reverse=True)
        kicker = counts_sorted[2][0] if len(counts_sorted) > 2 else None
        return (2, (pair_vals[0], pair_vals[1], kicker))
    if counts_sorted[0][1] == 2:
        pair = counts_sorted[0][0]
        kickers = [v for v in vals_desc if v != pair]
        return (1, (pair,) + tuple(kickers))
    return (0, tuple(vals_desc))

def evaluate_best_hand(cards7):
    best = None
    for combo in itertools.combinations(cards7, 5):
        score = hand_rank_5(combo)
        if best is None or score > best:
            best = score
    return best

# --- モンテカルロ勝率 ---
def monte_carlo_winrate(my_hole, community, trials=MC_TRIALS):
    wins, ties = 0, 0
    used = set(my_hole + community)
    for _ in range(trials):
        remaining = [c for c in FULL_DECK if c not in used]
        opp_hole = random.sample(remaining, 2)
        remaining2 = [c for c in remaining if c not in opp_hole]
        board_add = random.sample(remaining2, 5 - len(community))
        final_board = community + board_add
        my_score = evaluate_best_hand(my_hole + final_board)
        opp_score = evaluate_best_hand(opp_hole + final_board)
        if my_score > opp_score:
            wins += 1
        elif my_score == opp_score:
            ties += 1
    return (wins + ties * 0.5) / trials

# --- CPU行動 ---
def cpu_action(hole, community):
    winrate = monte_carlo_winrate(hole, community)
    if winrate < 0.3:
        return "fold", winrate
    elif winrate < 0.6:
        return "call", winrate
    else:
        return "raise", winrate

# --- ユーザー入力正規化 ---
def normalize_action(s):
    if not s:
        return None
    s = s.strip().lower()
    if s in ("f", "fold"):
        return "fold"
    if s in ("c", "call"):
        return "call"
    if s in ("r", "raise"):
        return "raise"
    return None

# --- メインゲーム ---
def play_game():
    user_chips = START_CHIPS
    cpu_chips = START_CHIPS

    while user_chips > 0 and cpu_chips > 0:
        # デッキ初期化
        deck = FULL_DECK.copy()
        random.shuffle(deck)
        user_hole = [deck.pop(), deck.pop()]
        cpu_hole = [deck.pop(), deck.pop()]
        community = []
        pot = 0

        print("\n=== 新しいハンド開始 ===")
        print(f"あなたのチップ: {user_chips}, CPUのチップ: {cpu_chips}")
        print(f"あなたの手札: {user_hole}")

        # ストリート進行
        for street_name, n_cards in [("プリフロップ", 0), ("フロップ", 3), ("ターン", 1), ("リバー", 1)]:
            if n_cards > 0:
                community += [deck.pop() for _ in range(n_cards)]
            print(f"\n--- {street_name} ---")
            print(f"場: {community} (ポット: {pot})")

            # ユーザー行動
            while True:
                act = normalize_action(input("行動 (call/raise/fold): "))
                if act:
                    break
                print("無効な入力。call/raise/fold を入力してください。")

            if act == "fold":
                print("あなたがフォールド → CPUの勝ち")
                cpu_chips += pot
                break

            # CPU行動
            cpu_act, wr = cpu_action(cpu_hole, community)
            print(f"CPUの行動: {cpu_act} (推定勝率 {wr:.1%})")

            if cpu_act == "fold":
                print("CPUがフォールド → あなたの勝ち！")
                user_chips += pot
                break

            # ベット処理
            if act == "raise":
                if user_chips >= RAISE_AMOUNT:
                    user_chips -= RAISE_AMOUNT
                    pot += RAISE_AMOUNT
                else:
                    print("チップ不足でレイズできません。チェック扱い。")
            if cpu_act == "raise":
                if cpu_chips >= RAISE_AMOUNT:
                    cpu_chips -= RAISE_AMOUNT
                    pot += RAISE_AMOUNT

            # 両者が残っていれば次のストリートへ
            if street_name == "リバー":
                # ショーダウン
                print("\n=== ショーダウン ===")
                print(f"あなた: {user_hole} + {community}")
                print(f"CPU  : {cpu_hole} + {community}")
                user_score = evaluate_best_hand(user_hole + community)
                cpu_score = evaluate_best_hand(cpu_hole + community)
                print(f"あなたの役: {user_score}")
                print(f"CPUの役  : {cpu_score}")
                if user_score > cpu_score:
                    print("🎉 あなたの勝ち！")
                    user_chips += pot
                elif cpu_score > user_score:
                    print("🤖 CPUの勝ち！")
                    cpu_chips += pot
                else:
                    print("🤝 引き分け！")
                    user_chips += pot // 2
                    cpu_chips += pot // 2

        # 所持チップ確認
        print(f"終了時: あなた {user_chips}, CPU {cpu_chips}")

    print("\n=== ゲーム終了 ===")
    if user_chips > 0:
        print("あなたの総合勝ち！🎉")
    else:
        print("CPUの総合勝ち…🤖")

# 実行
if __name__ == "__main__":
    play_game()