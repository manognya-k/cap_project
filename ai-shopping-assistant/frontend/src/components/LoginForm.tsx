type LoginFormProps = {
  email: string;
  password: string;
  loading: boolean;
  error: string | null;
  onEmailChange: (value: string) => void;
  onPasswordChange: (value: string) => void;
  onSubmit: () => void;
};

export function LoginForm(props: LoginFormProps) {
  return (
    <div className="mx-auto max-w-md rounded-3xl border border-white/60 bg-white/80 p-8 shadow-xl backdrop-blur">
      <p className="text-sm uppercase tracking-[0.3em] text-leaf">Local Demo Access</p>
      <h1 className="mt-3 font-display text-4xl text-ink">AI Shopping Assistant</h1>
      <p className="mt-3 text-sm text-slate-600">
        Sign in with the seeded demo account to try the conversational product discovery flow.
      </p>
      <div className="mt-6 space-y-4">
        <input
          className="w-full rounded-2xl border border-slate-200 px-4 py-3 outline-none focus:border-ember"
          value={props.email}
          onChange={(event) => props.onEmailChange(event.target.value)}
          placeholder="Email"
        />
        <input
          className="w-full rounded-2xl border border-slate-200 px-4 py-3 outline-none focus:border-ember"
          type="password"
          value={props.password}
          onChange={(event) => props.onPasswordChange(event.target.value)}
          placeholder="Password"
        />
        <button
          className="w-full rounded-2xl bg-ink px-4 py-3 font-medium text-white transition hover:bg-slate-800 disabled:opacity-50"
          disabled={props.loading}
          onClick={props.onSubmit}
        >
          {props.loading ? "Signing in..." : "Sign in"}
        </button>
      </div>
      <p className="mt-4 text-xs text-slate-500">Demo: demo@shop.com / Demo@123</p>
      {props.error ? <p className="mt-2 text-sm text-red-600">{props.error}</p> : null}
    </div>
  );
}
