import chess
import chess.pgn
import chess.engine
import argparse
import json

def find_skewers(board):
    skw = []
    sliding = [chess.BISHOP, chess.ROOK, chess.QUEEN]
    val_rank = {chess.KING: 1000, chess.QUEEN: 9, chess.ROOK: 5, chess.BISHOP: 3, chess.KNIGHT: 3, chess.PAWN: 1}

    dirc = [9, 7, -9, -7, 1, -1, 8, -8]

    for sq in chess.SQUARES:
        piece = board.piece_at(sq)
        if piece and piece.piece_type in sliding and piece.color == board.turn:
            for step in dirc:
                first = None
                second = None
                cur = sq
                while True:
                    cur += step
                    if cur < 0 or cur > 63:
                        break
                    if abs(chess.square_file(cur) - chess.square_file(cur - step)) > 1:
                        break
                    occ = board.piece_at(cur)
                    if occ:
                        if not first:
                            first = (cur, occ)
                        else:
                            second = (cur, occ)
                            break
                if first and second:
                    sq1, p1 = first
                    sq2, p2 = second
                    if (p1.color != piece.color and
                        val_rank.get(p1.piece_type, 0) > val_rank.get(p2.piece_type, 0) and
                        p2.color == piece.color):
                        skw.append({
                            "attacker": piece.symbol(),
                            "high_value": p1.symbol(),
                            "low_value": p2.symbol(),
                            "from": chess.square_name(sq),
                            "to": chess.square_name(sq1)
                        })
    return skw

def find_pins(board):
    pins = []
    for sq in chess.SQUARES:
        if board.is_pinned(board.turn, sq):
            piece = board.piece_at(sq)
            if piece:
                pins.append({
                    "piece": piece.symbol(),
                    "square": chess.square_name(sq)
                })
    return pins

def check_tactics(before_board, played_move, best_move, pins_before, skewers_before, pins_after, skewers_after):
    executed = []
    missed = []
    allowed = []

    # executed: new pins/skewers appeared after move
    if len(pins_after) > len(pins_before):
        executed.append({"tactic": "pin"})
    if len(skewers_after) > len(skewers_before):
        executed.append({"tactic": "skewer"})

    # missed: best move would cause pins/skewers but played move didn't
    temp = before_board.copy()
    temp.push(best_move)
    pins_best = find_pins(temp)
    skewers_best = find_skewers(temp)
    if len(pins_best) > len(pins_before) and len(pins_after) == len(pins_before):
        missed.append({"tactic": "pin"})
    if len(skewers_best) > len(skewers_before) and len(skewers_after) == len(skewers_before):
        missed.append({"tactic": "skewer"})

    # allowed: after move, opponent can create pin/skewer
    temp2 = before_board.copy()
    temp2.push(played_move)
    temp2.turn = not temp2.turn
    opp_pins = find_pins(temp2)
    opp_skewers = find_skewers(temp2)
    if opp_pins:
        allowed.append({"tactic": "pin"})
    if opp_skewers:
        allowed.append({"tactic": "skewer"})

    return executed, missed, allowed

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pgn", required=True)
    parser.add_argument("--stockfish", required=True)
    parser.add_argument("--max_games", type=int, default=5)
    parser.add_argument("--engine_time", type=float, default=0.05)
    args = parser.parse_args()

    engine = chess.engine.SimpleEngine.popen_uci(args.stockfish)
    results = {}

    with open(args.pgn) as pgn_file:
        for gnum in range(1, args.max_games + 1):
            game = chess.pgn.read_game(pgn_file)
            if not game:
                break
            board = game.board()
            results[f"game_{gnum}"] = {"executed": [], "missed": [], "allowed": []}

            for move_num, move in enumerate(game.mainline_moves(), start=1):
                pins_before = find_pins(board)
                skewers_before = find_skewers(board)

                info = engine.analyse(board, chess.engine.Limit(time=args.engine_time))
                best_move = info.get("pv", [move])[0]

                before_move_board = board.copy()
                board.push(move)

                pins_after = find_pins(board)
                skewers_after = find_skewers(board)

                executed, missed, allowed = check_tactics(
                    before_move_board, move, best_move,
                    pins_before, skewers_before, pins_after, skewers_after
                )

                for e in executed:
                    e.update({"move_number": move_num})
                    results[f"game_{gnum}"]["executed"].append(e)
                for m in missed:
                    m.update({"move_number": move_num})
                    results[f"game_{gnum}"]["missed"].append(m)
                for a in allowed:
                    a.update({"move_number": move_num})
                    results[f"game_{gnum}"]["allowed"].append(a)

    engine.quit()

    with open("results.json", "w") as out_file:
        json.dump(results, out_file, indent=2)

    print("Success! check results.json")

if __name__ == "__main__":
    main()
