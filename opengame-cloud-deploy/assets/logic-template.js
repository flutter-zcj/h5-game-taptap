// OpenGame 确定性游戏逻辑模板（ESM）。
// 复制为 games/<projectId>/logic.js 后按玩法替换 TODO 部分。
// 约束：禁止 Math.random()/Date.now()；applyAction 返回新 state，不修改入参；仅用 ctx.random。

export const TURN_TICKS = 1800; // 30s @60fps，用于挂机判负（需 < simulate maxTicks）
export const meta = { minPlayers: 1, maxPlayers: 1, serverTick: true };

export function setup(_ctx, [player]) {
  return {
    player,
    value: 0,          // TODO: 替换为真实状态
    moves: 0,
    result: null,      // null | 'win' | 'loss'
    winner: 0,
    score: 0,
    remaining: TURN_TICKS,
    phase: 'playing',
    lastMove: null,
  };
}

export function validateAction(state, player, action) {
  if (!state || state.result !== null) return false;
  if (player !== state.player) return false;
  return !!action && action.type === 'do' && Number.isFinite(action.amount);
}

export function applyAction(state, _player, action, ctx) {
  if (!state || state.result !== null) return state;

  // 运行时每 tick 调用一次（serverTick: true）
  if (action && action.type === 'tick') {
    const remaining = Math.max(0, state.remaining - 1);
    if (remaining <= 0) {
      return { ...state, remaining: 0, result: 'loss', winner: 2, phase: 'over' };
    }
    return { ...state, remaining };
  }

  if (!action || action.type !== 'do') return state;

  // TODO: 替换为真实规则（含 AI 应手、胜负判断、计分）
  const value = state.value + action.amount;
  const moves = state.moves + 1;
  const score = state.score + 10;
  const win = value >= 100;
  const loss = value <= -100 || moves >= 60;
  return {
    ...state,
    value,
    moves,
    score: win ? score + 500 : score,
    result: win ? 'win' : loss ? 'loss' : null,
    winner: win ? 1 : loss ? 2 : 0,
    phase: win || loss ? 'over' : 'playing',
    remaining: win || loss ? 0 : TURN_TICKS,
    lastMove: { amount: action.amount },
  };
}

export function isGameOver(state) {
  return { over: state.result !== null, winners: state.result === 'win' ? [state.player] : [] };
}

export function viewFor(state) {
  return {
    value: state.value,
    moves: state.moves,
    result: state.result,
    winner: state.winner,
    score: state.score,
    remaining: state.remaining,
    phase: state.phase,
    lastMove: state.lastMove,
  };
}

export function summarize(state) {
  return {
    result: state.result,
    score: state.score,
    moves: state.moves,
    remaining: state.remaining,
    phase: state.phase,
  };
}

// TODO: 用本地 Node 搜索脚本针对同一 AI 验证后的必胜动作序列替换
export function referenceRoute() {
  return [
    { fromTick: 5, toTick: 5, action: { type: 'do', amount: 100 } },
  ];
}

export function runSelfTests() {
  const start = setup(null, ['player-1']);
  const winState = applyAction(start, 'player-1', { type: 'do', amount: 100 }, null);
  let idle = start;
  for (let i = 0; i < TURN_TICKS + 2; i++) idle = applyAction(idle, null, { type: 'tick' }, null);
  return {
    referenceWins: { pass: winState.result === 'win', detail: 'Reference action reaches a win.' },
    idleLoses: { pass: idle.result === 'loss', detail: 'Idle player loses when the timer expires.' },
    rejectsBadAction: {
      pass: !validateAction(start, 'player-1', { type: 'do', amount: 'x' }),
      detail: 'Invalid actions are rejected.',
    },
  };
}
