# Reference system parameters

These are the settings of the historical reference system. Changes in the one-factor experiments are given in design/plan.json. The archived logical contract is in data/figure1_contract.json. Code and CF2X model files are included in the companion reproduction package.

## Physical Plant (PyBullet)

**Quadrotor model (CF2X)**. $m = 0.027$ kg; $I = \mathrm{diag}(1.4, 1.4, 2.17)\times 10^{-5} \text{kg}\cdot\text{m}^2$; $k_F = 3.16\times 10^{-10}$; $k_M = 7.94\times 10^{-12}$; $g = 9.8$ m/s$^2$; $\omega_{\max} \approx 21{,}702.64$ RPM; cylinder $r=0.06$ m, $h=0.025$ m

**Moving deck**. 2.0 kg box, $0.50 \times 0.50 \times 0.05$ m, top at $z=0.25$ m, lateral friction 0.8, restitution 0, 1-DOF $+x$ prismatic joint, 50 N motor force limit

**Initialization \& rates**. UAV at $(-0.50, y_0, 1.05)$ m with $y_0 \sim \mathcal{U}(-0.2, 0.2)$ m, $\phi \sim \mathcal{U}(0, 2\pi)$; rates: 240 Hz physics, 48 Hz inner, 24 Hz sensing, 12 Hz outer MPC


## MMAE and Harmonic Fit

**Six parallel KF members**. CV ($q_v\!=\!0.5$); 3$\times$CA ($q_a \in \{0.1, 1, 10\}$); Singer ($\alpha\!=\!1 \text{s}^{-1}, q_a\!=\!0.5$); Periodic ($\omega_0\!=\!\pi/2$ rad/s, $q\!=\!\mathrm{diag}(0,0.05,0.02,0.02)$); $R = 0.015^2 \text{m}^2$/axis

**Prior covariances**. Uniform weights ($1/6$); initial position at first observation; CV $\mathrm{diag}(R,0.25)$; CA/Singer $\mathrm{diag}(R,0.25,1)$; Periodic $\mathrm{diag}(R,0.25,0.25,0.25)$

**Shared harmonic fit**. Basis $[1,\tau,\sin(2\pi\tau),\cos(2\pi\tau)]$, $\tau=(k_i-k)/960$; SVD cutoff $10^{-10}$; valid if $n\!\ge\!8$, $\mathrm{rank}\!=\!4$, $\kappa \le 10^4$, finite output


## Outer MPC and Inner PID

**Horizontal MPC (SLSQP)**. 12 nodes, $d = 1/12$ s; $Q_p=4, Q_v=2$ ($2\times$ at node 12), $R_u=R_{\Delta u}=0.1$; $|u_\xi|\le 2/\sqrt{2} \text{m/s}^2$, $v_{\max}=2.5/\sqrt{2}$ m/s; maxiter 60, ftol $10^{-7}$; fallback $a^* + 3(p^*-p_0) + 3(v^*-v_0)$ clipped to 2 m/s$^2$

**Inner DSL-PID gains**. Position $K_P=(0.4,0.4,1.25)$, $K_I=(0.05,0.05,0.05)$, $K_D=(0.2,0.2,0.5)$; Attitude $K_{P,\tau}=(70000,70000,60000)$, $K_{I,\tau}=(0,0,500)$, $K_{D,\tau}=(20000,20000,12000)$; force feedforward $m[u_x,u_y,0]^\top$

**Integral clipping**. Horizontal $\pm 2.0$, vertical $\pm 0.15$; zero yaw reference


## Supervisor and Scorer

**Descent eligibility**. Active from $t=3.0$ s: $\|\hat{p}_r\|+2\sigma \le 0.18$ m, $\|\hat{v}_r\| \le 0.30$ m/s, $\tau_{\mathrm{age}} \le 0.75$ s; continuous dwell $\ge 0.25$ s (60 ticks) and $z_{\mathrm{ref}} \ge 0.70$ m

**Vertical reference**. Start 1.05 m; descent slope $-0.25$ m/s to floor 0.2625 m; recovery slope $+0.25$ m/s toward 0.70 m

**Completion contract**. Top contact ($n_z \ge 0.95$, $|z-0.25|\le 0.002$ m), offset $\le 0.18$ m, $v_{xy}\le 0.30$ m/s, $|v_z|\le 0.35$ m/s, tilt $\le 15^\circ$; 36-step spin-down + 120 consecutive zero-RPM support steps (offset $\le 0.18$ m, $v_{xy}\le 0.15$ m/s) before 12.000 s

For the nominal 12 s deadline, a contact at state c is followed by the first zero-RPM command at c + 36 and the first supported post-command state at c + 37. The 120th support state is c + 156. For other deadlines the last admissible contact is the final tick less 156. The initial altitude requirement remains 0.70 m in every setting. During recovery the target and re-entry floor change together. The contact geometry limit always remains 0.18 m.
