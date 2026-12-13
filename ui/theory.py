"""Theory behind each measurement, shown by the Theory button next to the tool titles and at the end of each tool
page (ui/layout.py).

Every topic is a list of (tab title, Markdown with LaTeX) plus a line of references. Texts are bilingual through
L(vi, en), so they need no entry in ui/i18n_en.py.
"""
from __future__ import annotations

from typing import Callable, Dict, List, Tuple

from ui.i18n import L

Section = Tuple[str, str]


# --------------------------------------------------------------------------------------
# Data import
# --------------------------------------------------------------------------------------
def _data() -> List[Section]:
    return [(L("Quy ước dữ liệu", "Data conventions"), L(r"""
#### Định dạng & nhận dạng cột
App đọc file văn bản (.csv, .txt, .mpt, .dta ...) và Excel. Dấu phân cách, dấu thập phân, dòng tiêu đề, tên cột
và đơn vị được đoán tự động; hãy luôn kiểm tra bảng **gán cột & đơn vị** trước khi thêm vào workspace. Bên trong
app, số liệu được đổi về đơn vị SI: V, A, s, Ω, Hz (dung lượng tính bằng mAh).

#### Quy ước dấu
- **Trở kháng:** $Z = Z' + jZ''$. $Z''$ được lưu đúng dấu (âm với cung điện dung); đồ thị Nyquist vẽ $-Z''$.
  Nếu file lưu sẵn $-Z''$ (ví dụ cột `-Im(Z)` của EC-Lab), hãy đánh dấu ô tương ứng khi nhập.
- **Dòng điện:** dương = oxy hoá điện cực làm việc (sạc). Đảo dấu khi nhập nếu máy đo quy ước ngược lại.
- **Điện thế:** so với điện cực so sánh ghi trong nút **Kiểu đồ thị** ở thanh trên cùng (mặc định Li/Li⁺); chỉ dùng
  cho nhãn trục.

#### Giá trị nhãn
Mỗi bộ dữ liệu có thể mang một **giá trị nhãn** (SOC, chu kỳ, nhiệt độ, tốc độ quét ...). Nhãn dùng để sắp thứ
tự, tô màu gradient và làm trục y của các **contour** (DRT, dQ/dV).

#### Dữ liệu của bạn
File tải lên chỉ nằm trong bộ nhớ của phiên làm việc này: không ghi xuống đĩa server, người khác không xem được, và
mất khi đóng hoặc tải lại trang. Tải **workspace (.zip)** về máy bằng nút **Lưu** để làm tiếp lần sau (nút **Mở**).
""", r"""
#### Formats & column detection
The app reads text files (.csv, .txt, .mpt, .dta ...) and Excel. The delimiter, decimal mark, header line, column
names and units are detected automatically; always check the **column & unit mapping** table before adding the
data to the workspace. Inside the app all data are converted to SI units: V, A, s, Ω, Hz (capacity in mAh).

#### Sign conventions
- **Impedance:** $Z = Z' + jZ''$. $Z''$ is stored with its true sign (negative for capacitive arcs); Nyquist plots
  show $-Z''$. If your file already holds $-Z''$ (e.g. the EC-Lab column `-Im(Z)`), tick the matching box at import.
- **Current:** positive = oxidation of the working electrode (charge). Flip the sign at import if your instrument
  uses the opposite convention.
- **Potential:** versus the reference electrode written under **Plot style** in the top bar (Li/Li⁺ by default); used
  for axis labels only.

#### Label values
Each dataset can carry a **label value** (SOC, cycle, temperature, scan rate ...). Labels set the order and the
gradient colours, and are the y axis of the **contour maps** (DRT, dQ/dV).

#### Your data
Uploaded files live only in the memory of this session: nothing is written to the server's disk, nobody else can
see them, and they are gone when you close or reload the page. Download the **workspace (.zip)** with the **Save**
button to carry on later (**Open** button).
"""))]


def _data_refs() -> str:
    return ""


# --------------------------------------------------------------------------------------
# EIS & DRT
# --------------------------------------------------------------------------------------
def _eis() -> List[Section]:
    basics = L(r"""
Một kích thích hình sin biên độ nhỏ (thường 5–10 mV, hoặc dòng tương ứng) được áp quanh trạng thái cân bằng và
đáp ứng được đo ở từng tần số $f$ ($\omega = 2\pi f$):

$$
Z(\omega)=\frac{\tilde V(\omega)}{\tilde I(\omega)} = Z' + jZ'', \qquad |Z|=\sqrt{Z'^2+Z''^2}, \qquad
\varphi=\arctan\frac{Z''}{Z'}
$$

Phép đo chỉ có nghĩa khi hệ **tuyến tính, nhân quả và ổn định** trong suốt thời gian đo (kiểm tra bằng
Kramers–Kronig).

**Nyquist** ($-Z''$ theo $Z'$) cho thấy các quá trình dưới dạng cung; **Bode** ($|Z|$ và $\varphi$ theo $f$) cho
thấy tần số đặc trưng. Phổ điển hình của pin, đi từ tần số cao đến thấp:

| Vùng phổ | Ý nghĩa thường gặp |
|---|---|
| Giao điểm với trục thực ở tần số cao, $R_\Omega$ | Điện trở khối chất điện giải, tiếp xúc, dây dẫn |
| Cung ở tần số cao – trung bình | Lớp SEI/CEI, tiếp xúc hạt, ranh giới hạt (chất điện giải rắn) |
| Cung ở tần số trung bình – thấp | Chuyển điện tích $R_{ct}$ song song điện dung lớp kép $C_{dl}$ |
| Đường ~45° ở tần số thấp | Khuếch tán (Warburg) |

Mỗi cặp $R\parallel C$ có hằng số thời gian $\tau = RC$; đỉnh cung nằm ở $f_{\max} = 1/(2\pi RC)$.
Nhân trở kháng với diện tích điện cực ($\Omega\cdot\mathrm{cm^2}$) để so sánh các tế bào khác kích thước.
""", r"""
A small sinusoidal perturbation (typically 5–10 mV, or the equivalent current) is applied around equilibrium and
the response is measured at each frequency $f$ ($\omega = 2\pi f$):

$$
Z(\omega)=\frac{\tilde V(\omega)}{\tilde I(\omega)} = Z' + jZ'', \qquad |Z|=\sqrt{Z'^2+Z''^2}, \qquad
\varphi=\arctan\frac{Z''}{Z'}
$$

The measurement is meaningful only if the system is **linear, causal and stable** during the whole measurement
(checked with Kramers–Kronig).

The **Nyquist** plot ($-Z''$ vs $Z'$) shows the processes as arcs; the **Bode** plot ($|Z|$ and $\varphi$ vs $f$)
shows their characteristic frequencies. A typical battery spectrum, from high to low frequency:

| Spectral region | Usual meaning |
|---|---|
| High-frequency real-axis intercept, $R_\Omega$ | Bulk electrolyte, contacts, cables |
| High- to mid-frequency arc | SEI/CEI, particle contacts, grain boundaries (solid electrolytes) |
| Mid- to low-frequency arc | Charge transfer $R_{ct}$ in parallel with the double-layer capacitance $C_{dl}$ |
| ~45° line at low frequency | Diffusion (Warburg) |

Each $R\parallel C$ pair has a time constant $\tau = RC$; the arc apex lies at $f_{\max} = 1/(2\pi RC)$.
Multiply the impedance by the electrode area ($\Omega\cdot\mathrm{cm^2}$) to compare cells of different size.
""")
    circuits = L(r"""
**Các phần tử**

$$
Z_R = R, \qquad Z_C=\frac{1}{j\omega C}, \qquad Z_L = j\omega L, \qquad
Z_{CPE}=\frac{1}{Q\,(j\omega)^n}\ \ (0<n\le 1)
$$

Warburg bán vô hạn $Z_W = A_W(1-j)/\sqrt{\omega}$; Warburg hữu hạn ($T = \ell^2/D$, $\ell$ là chiều dài khuếch tán):

$$
Z_{Ws}=R\,\frac{\tanh\sqrt{j\omega T}}{\sqrt{j\omega T}}\ \ \text{(biên truyền qua)}, \qquad
Z_{Wo}=R\,\frac{\coth\sqrt{j\omega T}}{\sqrt{j\omega T}}\ \ \text{(biên chặn)}
$$

**Cú pháp mạch:** nối tiếp `A-B`, song song `p(A,B)`, ví dụ `R0-p(R1,CPE1)-p(R2-Wo1,CPE2)`.

**Fit** bằng bình phương tối thiểu phi tuyến phức (CNLS), cực tiểu

$$
\chi^2=\sum_i \frac{(Z'_i-\hat Z'_i)^2+(Z''_i-\hat Z''_i)^2}{|Z_i|^2}
$$

(trọng số mô-đun; có thể chọn trọng số đều). Tham số được fit trong thang log nên luôn dương; sai số tham số lấy
từ ma trận hiệp phương sai (Jacobian) tại nghiệm.

**Điện dung hiệu dụng** của cặp $R\parallel CPE$: $C_{\mathrm{eff}}=Q^{1/n}R^{(1-n)/n}$, $\tau = RC_{\mathrm{eff}}$.
CPE với $n\approx1$ gần như tụ lý tưởng; $n\approx0.5$ giống khuếch tán.

**Lưu ý:** nhiều mạch khác nhau có thể fit cùng một phổ. Chọn mạch theo cơ chế vật lý, dùng ít phần tử nhất có
thể, và kiểm chứng bằng DRT hoặc sự thay đổi theo SOC, nhiệt độ.
""", r"""
**Elements**

$$
Z_R = R, \qquad Z_C=\frac{1}{j\omega C}, \qquad Z_L = j\omega L, \qquad
Z_{CPE}=\frac{1}{Q\,(j\omega)^n}\ \ (0<n\le 1)
$$

Semi-infinite Warburg $Z_W = A_W(1-j)/\sqrt{\omega}$; finite Warburg ($T = \ell^2/D$, $\ell$ the diffusion length):

$$
Z_{Ws}=R\,\frac{\tanh\sqrt{j\omega T}}{\sqrt{j\omega T}}\ \ \text{(transmissive)}, \qquad
Z_{Wo}=R\,\frac{\coth\sqrt{j\omega T}}{\sqrt{j\omega T}}\ \ \text{(reflective)}
$$

**Circuit syntax:** series `A-B`, parallel `p(A,B)`, e.g. `R0-p(R1,CPE1)-p(R2-Wo1,CPE2)`.

**Fitting** uses complex non-linear least squares (CNLS), minimising

$$
\chi^2=\sum_i \frac{(Z'_i-\hat Z'_i)^2+(Z''_i-\hat Z''_i)^2}{|Z_i|^2}
$$

(modulus weighting; unit weighting is also available). Parameters are fitted on a log scale so they stay
positive; their standard errors come from the covariance (Jacobian) matrix at the solution.

**Effective capacitance** of an $R\parallel CPE$ pair: $C_{\mathrm{eff}}=Q^{1/n}R^{(1-n)/n}$, $\tau = RC_{\mathrm{eff}}$.
A CPE with $n\approx1$ is a nearly ideal capacitor; $n\approx0.5$ resembles diffusion.

**Caution:** many different circuits can fit the same spectrum. Choose the circuit from the physics, use as few
elements as possible, and cross-check with the DRT or with trends versus SOC and temperature.
""")
    kk = L(r"""
Các hệ thức **Kramers–Kronig** (KK) liên hệ phần thực và phần ảo của trở kháng của mọi hệ tuyến tính, nhân quả,
ổn định. Dữ liệu vi phạm KK (hệ trôi trong lúc đo, nhiệt độ thay đổi, biên độ quá lớn, nhiễu) không nên dùng để fit
mạch hay tính DRT.

**Lin-KK** (Boukamp 1995; Schönleber 2014) fit phổ bằng $M$ phần tử $RC$ có $\tau_k$ cố định, phân bố đều theo
log trong khoảng $[1/\omega_{\max},\,1/\omega_{\min}]$, cộng với $R_0$, $L$ và một tụ nối tiếp:

$$
\hat Z(\omega)=R_0+j\omega L+\frac{1}{j\omega C}+\sum_{k=1}^{M}\frac{R_k}{1+j\omega\tau_k}
$$

Bài toán là tuyến tính nên luôn có nghiệm. $M$ được tăng dần cho đến khi

$$
\mu = 1-\frac{\sum_{R_k<0}|R_k|}{\sum_{R_k\ge 0}|R_k|} \le c \quad (c = 0.85)
$$

để không fit cả nhiễu. Phần dư tương đối:
$\Delta_{re}=(Z'_i-\hat Z'_i)/|Z_i|$, $\ \Delta_{im}=(Z''_i-\hat Z''_i)/|Z_i|$.

- Phần dư nhỏ (≲ 1 %) và ngẫu nhiên quanh 0 → dữ liệu hợp lệ.
- Lệch có hệ thống ở tần số thấp → hệ thay đổi trong lúc đo (SOC, nhiệt độ, SEI đang phát triển).
- Lệch ở tần số cao → cảm kháng dây dẫn hoặc giới hạn của máy đo.
""", r"""
The **Kramers–Kronig** (KK) relations link the real and imaginary parts of the impedance of any linear, causal and
stable system. Data that violate KK (drift during the measurement, temperature changes, too large an amplitude,
noise) should not be used for circuit fitting or DRT.

**Lin-KK** (Boukamp 1995; Schönleber 2014) fits the spectrum with $M$ $RC$ elements whose $\tau_k$ are fixed and
log-spaced over $[1/\omega_{\max},\,1/\omega_{\min}]$, plus $R_0$, $L$ and a series capacitor:

$$
\hat Z(\omega)=R_0+j\omega L+\frac{1}{j\omega C}+\sum_{k=1}^{M}\frac{R_k}{1+j\omega\tau_k}
$$

The problem is linear, so it always has a solution. $M$ is increased until

$$
\mu = 1-\frac{\sum_{R_k<0}|R_k|}{\sum_{R_k\ge 0}|R_k|} \le c \quad (c = 0.85)
$$

so that the noise is not fitted. Relative residuals:
$\Delta_{re}=(Z'_i-\hat Z'_i)/|Z_i|$, $\ \Delta_{im}=(Z''_i-\hat Z''_i)/|Z_i|$.

- Small (≲ 1 %) residuals scattered randomly around 0 → valid data.
- Systematic deviation at low frequency → the system changed during the measurement (SOC, temperature, growing SEI).
- Deviation at high frequency → cable inductance or instrument limits.
""")
    drt = L(r"""
Thay vì chọn trước một mạch tương đương, DRT coi phổ là tổng liên tục của vô số phần tử $RC$:

$$
Z(\omega)=R_\infty+j\omega L+\int_{-\infty}^{\infty}\frac{\gamma(\ln\tau)}{1+j\omega\tau}\,d\ln\tau
$$

$\gamma(\ln\tau)$ (đơn vị Ω) là **phân bố thời gian hồi phục**. Mỗi quá trình cho một đỉnh tại $\tau_p$ (tần số
đặc trưng $f_p = 1/(2\pi\tau_p)$); **diện tích dưới đỉnh là điện trở phân cực** của quá trình đó, và tổng
$R_{pol}=\int\gamma\,d\ln\tau$.

**Cách tính.** Tìm $\gamma$ từ $Z$ là bài toán ngược *không chỉnh* (ill-posed): nghiệm rất nhạy với nhiễu. App
khai triển $\gamma$ trên các hàm cơ sở Gauss (RBF, như DRTtools), đưa về hệ tuyến tính $A\mathbf x\approx Z$ cho
cả phần thực và phần ảo, rồi giải bằng **điều chuẩn Tikhonov** với ràng buộc không âm (NNLS):

$$
\min_{\mathbf x\ge 0}\ \lVert A_{re}\mathbf x - Z'\rVert^2+\lVert A_{im}\mathbf x - Z''\rVert^2
+\lambda\,\lVert D_k\mathbf x\rVert^2
$$

$D_k$ là đạo hàm bậc $k$ (1 hoặc 2) của $\gamma$: số hạng này phạt các dao động.

**Chọn λ.** λ nhỏ → đỉnh giả, dao động; λ lớn → đỉnh bị làm trơn và chập vào nhau. Nút *Gợi ý λ* dùng **kiểm định
chéo Re–Im** (Saccoccio 2014): tính DRT chỉ từ phần thực và chỉ từ phần ảo, rồi chọn λ để hai nghiệm khớp nhau
nhất. Thường $\lambda\sim10^{-4}$–$10^{-2}$.

**Diễn giải** (pin Li-ion, chỉ mang tính định hướng):

| $\tau$ (s) | Quá trình thường gặp |
|---|---|
| $10^{-7}$–$10^{-5}$ | Khối / ranh giới hạt của chất điện giải rắn |
| $10^{-5}$–$10^{-3}$ | SEI/CEI, tiếp xúc hạt–hạt và hạt–collector |
| $10^{-3}$–$10^{-1}$ | Chuyển điện tích |
| $>10^{-1}$ | Khuếch tán (DRT mô tả Warburg kém, có thể sinh chuỗi đỉnh giả) |

**Điều kiện:** dữ liệu phải đạt KK; phần cảm kháng ($Z''>0$ ở tần số cao) được tách bằng $L$ hoặc cắt bỏ. Việc
gán đỉnh nên dựa trên sự thay đổi theo SOC, nhiệt độ, hoặc so sánh với tế bào đối xứng.
""", r"""
Instead of choosing an equivalent circuit beforehand, the DRT treats the spectrum as a continuous sum of $RC$
elements:

$$
Z(\omega)=R_\infty+j\omega L+\int_{-\infty}^{\infty}\frac{\gamma(\ln\tau)}{1+j\omega\tau}\,d\ln\tau
$$

$\gamma(\ln\tau)$ (in Ω) is the **distribution of relaxation times**. Each process gives a peak at $\tau_p$
(characteristic frequency $f_p = 1/(2\pi\tau_p)$); **the area under a peak is the polarisation resistance** of that
process, and the total is $R_{pol}=\int\gamma\,d\ln\tau$.

**Computation.** Recovering $\gamma$ from $Z$ is an *ill-posed* inverse problem: the solution is very sensitive to
noise. The app expands $\gamma$ on Gaussian basis functions (RBF, as in DRTtools), which gives a linear system
$A\mathbf x\approx Z$ for both the real and the imaginary part, solved by **Tikhonov regularisation** with a
non-negativity constraint (NNLS):

$$
\min_{\mathbf x\ge 0}\ \lVert A_{re}\mathbf x - Z'\rVert^2+\lVert A_{im}\mathbf x - Z''\rVert^2
+\lambda\,\lVert D_k\mathbf x\rVert^2
$$

$D_k$ is the $k$-th derivative (1st or 2nd) of $\gamma$: this term penalises oscillations.

**Choosing λ.** Small λ → spurious peaks and oscillations; large λ → peaks smoothed out and merged. The *Suggest λ*
button uses **Re–Im cross-validation** (Saccoccio 2014): the DRT is computed from the real part only and from the
imaginary part only, and λ is chosen where the two solutions agree best. Typically $\lambda\sim10^{-4}$–$10^{-2}$.

**Interpretation** (Li-ion cells, indicative only):

| $\tau$ (s) | Usual process |
|---|---|
| $10^{-7}$–$10^{-5}$ | Bulk / grain boundaries of solid electrolytes |
| $10^{-5}$–$10^{-3}$ | SEI/CEI, particle–particle and particle–current-collector contacts |
| $10^{-3}$–$10^{-1}$ | Charge transfer |
| $>10^{-1}$ | Diffusion (the DRT describes a Warburg poorly and may show a series of artefact peaks) |

**Requirements:** the data must pass the KK test; the inductive part ($Z''>0$ at high frequency) is handled by $L$
or cut off. Assign peaks from their changes with SOC and temperature, or by comparison with symmetric cells.
""")
    return [(L("EIS cơ bản", "EIS basics"), basics), (L("Mạch tương đương", "Equivalent circuits"), circuits),
            ("Kramers–Kronig", kk), ("DRT", drt)]


def _eis_refs() -> str:
    return ("M. E. Orazem, B. Tribollet, *Electrochemical Impedance Spectroscopy*, 2nd ed., Wiley (2017) · "
            "B. A. Boukamp, *J. Electrochem. Soc.* 142 (1995) 1885 · M. Schönleber, D. Klotz, E. Ivers-Tiffée, "
            "*Electrochim. Acta* 131 (2014) 20 · T. H. Wan, M. Saccoccio, C. Chen, F. Ciucci, *Electrochim. Acta* "
            "184 (2015) 483 · M. Saccoccio, T. H. Wan, C. Chen, F. Ciucci, *Electrochim. Acta* 147 (2014) 470 · "
            "G. J. Brug et al., *J. Electroanal. Chem.* 176 (1984) 275")


# --------------------------------------------------------------------------------------
# CV
# --------------------------------------------------------------------------------------
def _cv() -> List[Section]:
    basics = L(r"""
Điện thế được quét tuyến tính với tốc độ $\nu$ (V/s) qua lại giữa hai giới hạn và dòng được ghi theo điện thế.
Các đại lượng: thế đỉnh $E_{pa}$, $E_{pc}$; dòng đỉnh $i_{pa}$, $i_{pc}$; $\Delta E_p = E_{pa}-E_{pc}$;
$E_{1/2}=(E_{pa}+E_{pc})/2\approx E^{0\prime}$.

- Phản ứng **thuận nghịch** (Nernst), khuếch tán phẳng, 25 °C: $\Delta E_p \approx 59/n$ mV, không đổi theo $\nu$;
  $|i_{pa}/i_{pc}|\approx 1$.
- Phản ứng **gần thuận nghịch**: $\Delta E_p$ tăng theo $\nu$.
- Với điện cực pin (xen cài, chuyển pha), $\Delta E_p$ còn gồm sụt thế ohm và độ trễ của chuyển pha, nên thường
  lớn hơn nhiều so với 59/n mV.

App tách chu kỳ theo chiều quét; chu kỳ đầu thường khác các chu kỳ sau (hình thành SEI, hoạt hoá vật liệu).
""", r"""
The potential is swept linearly at a rate $\nu$ (V/s) back and forth between two limits and the current is recorded
versus potential. Quantities: peak potentials $E_{pa}$, $E_{pc}$; peak currents $i_{pa}$, $i_{pc}$;
$\Delta E_p = E_{pa}-E_{pc}$; $E_{1/2}=(E_{pa}+E_{pc})/2\approx E^{0\prime}$.

- **Reversible** (Nernstian) reaction, planar diffusion, 25 °C: $\Delta E_p \approx 59/n$ mV, independent of $\nu$;
  $|i_{pa}/i_{pc}|\approx 1$.
- **Quasi-reversible** reaction: $\Delta E_p$ grows with $\nu$.
- For battery electrodes (insertion, phase changes) $\Delta E_p$ also contains the ohmic drop and the hysteresis of
  phase transitions, so it is usually much larger than 59/n mV.

The app splits the cycles by sweep direction; the first cycle often differs from the next ones (SEI formation,
activation).
""")
    rs = L(r"""
Với phản ứng thuận nghịch và khuếch tán bán vô hạn tới điện cực phẳng:

$$
i_p = 0.4463\,nFAC\sqrt{\frac{nF\nu D}{RT}}
\quad\xrightarrow{\ 25\,^\circ\mathrm{C}\ }\quad
i_p = 2.69\times10^{5}\,n^{3/2}A\,C\,D^{1/2}\,\nu^{1/2}
$$

($i_p$ A, $A$ cm², $C$ mol/cm³, $D$ cm²/s, $\nu$ V/s). Đồ thị $i_p$ theo $\nu^{1/2}$ là đường thẳng qua gốc; từ hệ
số góc $s$:

$$
D=\left(\frac{s}{2.69\times10^{5}\,n^{3/2}A\,C}\right)^2
$$

**Lưu ý:** với điện cực xen cài, $D$ tính được là **hệ số khuếch tán biểu kiến**. Nó phụ thuộc mạnh vào cách chọn
$A$ (diện tích hình học hay BET) và $C$ (nồng độ ion trong vật liệu), nên chủ yếu dùng để so sánh giữa các mẫu.
""", r"""
For a reversible reaction with semi-infinite diffusion to a planar electrode:

$$
i_p = 0.4463\,nFAC\sqrt{\frac{nF\nu D}{RT}}
\quad\xrightarrow{\ 25\,^\circ\mathrm{C}\ }\quad
i_p = 2.69\times10^{5}\,n^{3/2}A\,C\,D^{1/2}\,\nu^{1/2}
$$

($i_p$ A, $A$ cm², $C$ mol/cm³, $D$ cm²/s, $\nu$ V/s). The plot of $i_p$ versus $\nu^{1/2}$ is a straight line
through the origin; from its slope $s$:

$$
D=\left(\frac{s}{2.69\times10^{5}\,n^{3/2}A\,C}\right)^2
$$

**Caution:** for insertion electrodes the result is an **apparent diffusion coefficient**. It depends strongly on
the choice of $A$ (geometric or BET area) and $C$ (ion concentration in the material), so it is mainly useful to
compare samples.
""")
    dunn = L(r"""
**b-value.** Dòng đỉnh theo tốc độ quét: $i_p = a\,\nu^{b}$, tức $\log i_p = \log a + b\log\nu$.

- $b = 0.5$: bị khống chế bởi khuếch tán (xen cài trong khối).
- $b = 1$: quá trình bề mặt / điện dung (lớp kép, giả điện dung).
- $0.5<b<1$: hỗn hợp.

**Phương pháp Dunn.** Tại mỗi điện thế $V$, dòng được tách thành phần điện dung (∝ $\nu$) và phần khuếch tán
(∝ $\nu^{1/2}$):

$$
i(V)=k_1\nu+k_2\nu^{1/2}
\quad\Longleftrightarrow\quad
\frac{i(V)}{\nu^{1/2}}=k_1\nu^{1/2}+k_2
$$

Hồi quy tuyến tính qua các tốc độ quét cho $k_1(V)$ và $k_2(V)$; phần điện dung ở tốc độ $\nu$ là đường $k_1\nu$,
và tỉ lệ đóng góp điện dung là tỉ số diện tích giữa đường $k_1\nu$ và đường CV đo được.

**Giả thiết:** cùng một điện cực ở mọi tốc độ quét, sụt thế ohm nhỏ, cơ chế không đổi theo tốc độ quét. Ở tốc độ
cao, phân cực làm đỉnh dịch chuyển và kết quả kém tin cậy.
""", r"""
**b-value.** Peak current versus scan rate: $i_p = a\,\nu^{b}$, i.e. $\log i_p = \log a + b\log\nu$.

- $b = 0.5$: diffusion-controlled (bulk insertion).
- $b = 1$: surface / capacitive process (double layer, pseudocapacitance).
- $0.5<b<1$: mixed.

**Dunn's method.** At each potential $V$ the current is split into a capacitive part (∝ $\nu$) and a diffusive
part (∝ $\nu^{1/2}$):

$$
i(V)=k_1\nu+k_2\nu^{1/2}
\quad\Longleftrightarrow\quad
\frac{i(V)}{\nu^{1/2}}=k_1\nu^{1/2}+k_2
$$

A linear regression over the scan rates gives $k_1(V)$ and $k_2(V)$; the capacitive current at rate $\nu$ is
$k_1\nu$, and the capacitive contribution is the ratio of the areas of the $k_1\nu$ curve and the measured CV.

**Assumptions:** the same electrode at every scan rate, a small ohmic drop, and a mechanism that does not change
with scan rate. At high rates, polarisation shifts the peaks and the result becomes unreliable.
""")
    return [(L("CV cơ bản", "CV basics"), basics), ("Randles–Sevcik", rs), ("b-value & Dunn", dunn)]


def _cv_refs() -> str:
    return ("A. J. Bard, L. R. Faulkner, *Electrochemical Methods*, 2nd ed., Wiley (2001), ch. 6 · J. Wang, "
            "J. Polleux, J. Lim, B. Dunn, *J. Phys. Chem. C* 111 (2007) 14925 · V. Augustyn, P. Simon, B. Dunn, "
            "*Energy Environ. Sci.* 7 (2014) 1597")


# --------------------------------------------------------------------------------------
# LSV
# --------------------------------------------------------------------------------------
def _lsv() -> List[Section]:
    return [(L("Cửa sổ ổn định điện hoá", "Electrochemical stability window"), L(r"""
Điện thế của một điện cực trơ (thép không gỉ, Pt, Al, Cu ...) được quét tuyến tính so với Li/Li⁺ với tốc độ chậm
(thường 0,1–1 mV/s) cho tới khi chất điện giải bắt đầu bị phân huỷ:

- **quét anot** (từ OCV lên cao) → giới hạn oxy hoá $E_{ox}$;
- **quét catot** (từ OCV xuống thấp) → giới hạn khử $E_{red}$.

Cửa sổ ổn định điện hoá: $\mathrm{ESW} = E_{ox} - E_{red}$.

**Hai cách xác định thế bắt đầu phân huỷ (onset):**

1. **Ngưỡng dòng:** thế đầu tiên (theo chiều quét) tại đó $|j|$ vượt ngưỡng chọn trước, ví dụ 10 µA/cm²; nội suy
   tuyến tính giữa hai điểm đo.
2. **Tiếp tuyến:** giao điểm của tiếp tuyến vùng nền (dòng nhỏ, gần phẳng) và tiếp tuyến vùng dòng tăng mạnh.

**Lưu ý:** kết quả phụ thuộc mạnh vào ngưỡng, tốc độ quét, vật liệu và diện tích điện cực, nhiệt độ. Điện cực trơ
phẳng thường cho giá trị lạc quan hơn điện cực composite chứa carbon diện tích lớn. Luôn ghi rõ tiêu chí khi báo
cáo; giữ thế theo bậc (potentiostatic hold) cho giới hạn chặt chẽ hơn.
""", r"""
The potential of an inert electrode (stainless steel, Pt, Al, Cu ...) is swept linearly versus Li/Li⁺ at a slow
rate (typically 0.1–1 mV/s) until the electrolyte starts to decompose:

- **anodic sweep** (from OCV upwards) → oxidation limit $E_{ox}$;
- **cathodic sweep** (from OCV downwards) → reduction limit $E_{red}$.

Electrochemical stability window: $\mathrm{ESW} = E_{ox} - E_{red}$.

**Two ways to place the decomposition onset:**

1. **Current threshold:** the first potential (in sweep order) where $|j|$ exceeds a chosen threshold, e.g.
   10 µA/cm², linearly interpolated between two data points.
2. **Tangents:** intersection of the tangent to the baseline (small, nearly flat current) and the tangent to the
   steep current rise.

**Caution:** the result depends strongly on the threshold, scan rate, electrode material and area, and temperature.
Flat inert electrodes usually give a more optimistic window than composite electrodes with high-surface carbon.
Always report the criterion; stepwise potentiostatic holds give a stricter limit.
"""))]


def _lsv_refs() -> str:
    return ("K. Xu, *Chem. Rev.* 104 (2004) 4303 · A. J. Bard, L. R. Faulkner, *Electrochemical Methods*, 2nd ed., "
            "Wiley (2001)")


# --------------------------------------------------------------------------------------
# Tafel / Butler–Volmer
# --------------------------------------------------------------------------------------
def _tafel() -> List[Section]:
    bv = L(r"""
Với phản ứng điện cực một bước, không bị giới hạn bởi chuyển khối:

$$
i = i_0\left[\exp\!\left(\frac{\alpha_a nF\eta}{RT}\right)-\exp\!\left(-\frac{\alpha_c nF\eta}{RT}\right)\right],
\qquad \eta = E-E_{eq}-iR_u
$$

- $i_0$: dòng (mật độ dòng) trao đổi, tốc độ phản ứng ở cân bằng;
- $\alpha_a,\ \alpha_c$: hệ số chuyển; với một bước trao đổi một electron $\alpha_a+\alpha_c\approx1$;
- $R_u$: điện trở không được bù.

App fit trực tiếp toàn bộ đường $i(\eta)$ (phần dư tính trên thang asinh để cân bằng vùng dòng nhỏ và lớn), có thể
fit cả $R_u$. Chế độ **đối xứng** ép $\alpha_c = 1-\alpha_a$.

**Vùng quá thế nhỏ** ($|\eta|\ll RT/F\approx 25.7$ mV ở 25 °C), phương trình trở thành tuyến tính:

$$
i\approx i_0\frac{nF}{RT}\,\eta \quad\Rightarrow\quad R_{ct}=\frac{RT}{nFi_0}
$$

Đây là liên hệ với điện trở chuyển điện tích đo bằng EIS (dùng $i_0$ theo mật độ dòng thì $R_{ct}$ tính theo
$\Omega\cdot\mathrm{cm^2}$).
""", r"""
For a one-step electrode reaction without mass-transport limitation:

$$
i = i_0\left[\exp\!\left(\frac{\alpha_a nF\eta}{RT}\right)-\exp\!\left(-\frac{\alpha_c nF\eta}{RT}\right)\right],
\qquad \eta = E-E_{eq}-iR_u
$$

- $i_0$: exchange current (density), the reaction rate at equilibrium;
- $\alpha_a,\ \alpha_c$: transfer coefficients; for a single one-electron step $\alpha_a+\alpha_c\approx1$;
- $R_u$: uncompensated resistance.

The app fits the whole $i(\eta)$ curve directly (residuals on an asinh scale to balance small and large currents),
optionally including $R_u$. The **symmetric** mode imposes $\alpha_c = 1-\alpha_a$.

**Low overpotential** ($|\eta|\ll RT/F\approx 25.7$ mV at 25 °C): the equation becomes linear,

$$
i\approx i_0\frac{nF}{RT}\,\eta \quad\Rightarrow\quad R_{ct}=\frac{RT}{nFi_0}
$$

which links it to the charge-transfer resistance measured by EIS (with $i_0$ as a current density, $R_{ct}$ is in
$\Omega\cdot\mathrm{cm^2}$).
""")
    tafel = L(r"""
Khi $|\eta|$ đủ lớn (thường > 50–100 mV), một nhánh của phương trình Butler–Volmer chiếm ưu thế:

$$
\log_{10}|i| = \log_{10} i_0 + \frac{\alpha nF}{2.303\,RT}\,|\eta|
$$

- **Độ dốc Tafel** $b = \dfrac{2.303\,RT}{\alpha nF}$ (mV/decade); với $\alpha = 0.5$, $n=1$, 25 °C thì
  $b \approx 118$ mV/dec.
- Ngoại suy đường thẳng về $\eta = 0$ cho $i_0$; từ $b$ suy ra $\alpha$.

**Chọn vùng fit:** đủ xa cân bằng để nhánh ngược không đáng kể, nhưng chưa bị giới hạn chuyển khối (dòng giới hạn
$i_L$) hoặc sụt thế ohm $iR_u$ (làm đường Tafel cong; cần bù $iR$).

**Tế bào đối xứng Li|Li:** đường phân cực quét chậm cho $i_0$ và $\alpha$ của phản ứng Li⁺/Li. Quá thế đo được là
tổng của hai điện cực, nên khi so sánh với giá trị của một điện cực cần mô hình phù hợp.
""", r"""
When $|\eta|$ is large enough (typically > 50–100 mV), one branch of the Butler–Volmer equation dominates:

$$
\log_{10}|i| = \log_{10} i_0 + \frac{\alpha nF}{2.303\,RT}\,|\eta|
$$

- **Tafel slope** $b = \dfrac{2.303\,RT}{\alpha nF}$ (mV/decade); for $\alpha = 0.5$, $n=1$ at 25 °C,
  $b \approx 118$ mV/dec.
- Extrapolating the line to $\eta = 0$ gives $i_0$; $\alpha$ follows from $b$.

**Choosing the fit range:** far enough from equilibrium for the reverse branch to be negligible, but before
mass-transport limitation (limiting current $i_L$) or the ohmic drop $iR_u$ (which bends the Tafel line; apply an
$iR$ correction).

**Li|Li symmetric cells:** a slow polarisation sweep gives $i_0$ and $\alpha$ of the Li⁺/Li reaction. The measured
overpotential is the sum over both electrodes, so a suitable model is needed when comparing with single-electrode
values.
""")
    return [("Butler–Volmer", bv), ("Tafel", tafel)]


def _tafel_refs() -> str:
    return "A. J. Bard, L. R. Faulkner, *Electrochemical Methods*, 2nd ed., Wiley (2001), ch. 3"


# --------------------------------------------------------------------------------------
# GCD & dQ/dV
# --------------------------------------------------------------------------------------
def _gcd() -> List[Section]:
    gcd = L(r"""
Tế bào được sạc / xả với dòng không đổi $I$ giữa hai thế giới hạn, ghi lại $V(t)$.

- **Dung lượng** $Q=\int|I|\,dt$ (mAh); dung lượng riêng theo khối lượng hoạt chất (mAh/g) hoặc theo diện tích
  (mAh/cm²).
- **C-rate:** $1C$ là dòng sạc/xả hết dung lượng danh định trong 1 giờ; $C/10$ là trong 10 giờ.
- **Hiệu suất Coulomb** $CE = Q_{\text{ra}}/Q_{\text{vào}}$ trong cùng một chu kỳ (half-cell catot:
  $Q_{\text{xả}}/Q_{\text{sạc}}$).
- **Năng lượng** $E=\int V|I|\,dt$; thế trung bình $\bar V = E/Q$; hiệu suất năng lượng
  $E_{\text{xả}}/E_{\text{sạc}}$.
- **Duy trì dung lượng** $Q_n/Q_{\text{ref}}$ so với một chu kỳ tham chiếu.
- **Sụt thế IR** khi đổi dòng: $\Delta V = I\,R$ → điện trở trong.
- **Độ trễ thế** $\bar V_{\text{sạc}}-\bar V_{\text{xả}}$ phản ánh tổng phân cực (ohm, động học, khuếch tán).
""", r"""
The cell is charged / discharged at a constant current $I$ between two voltage limits while $V(t)$ is recorded.

- **Capacity** $Q=\int|I|\,dt$ (mAh); specific capacity per mass of active material (mAh/g) or per area (mAh/cm²).
- **C-rate:** $1C$ is the current that charges/discharges the nominal capacity in 1 hour; $C/10$ in 10 hours.
- **Coulombic efficiency** $CE = Q_{\text{out}}/Q_{\text{in}}$ within one cycle (cathode half-cell:
  $Q_{\text{discharge}}/Q_{\text{charge}}$).
- **Energy** $E=\int V|I|\,dt$; mean voltage $\bar V = E/Q$; energy efficiency
  $E_{\text{discharge}}/E_{\text{charge}}$.
- **Capacity retention** $Q_n/Q_{\text{ref}}$ relative to a reference cycle.
- **IR drop** when the current switches: $\Delta V = I\,R$ → internal resistance.
- **Voltage hysteresis** $\bar V_{\text{charge}}-\bar V_{\text{discharge}}$ reflects the total polarisation (ohmic,
  kinetic, diffusion).
""")
    dq = L(r"""
**Dung lượng vi phân (ICA)** — $dQ/dV$ theo $V$. Mỗi bình nguyên thế trên đường sạc-xả (phản ứng hai pha, chuyển
pha) cho một **đỉnh**; vùng dung dịch rắn cho đường rộng, thấp.

- Đỉnh dịch chuyển theo chu kỳ → phân cực / điện trở tăng.
- Diện tích đỉnh giảm → mất vật liệu hoạt động (LAM) hoặc mất Li hoạt động (LLI).
- So sánh đỉnh sạc và xả → độ trễ của từng phản ứng.

**Cách tính:** đạo hàm số trên dữ liệu thô rất nhiễu, nên app chia trục thế thành các khoảng (bin) $\Delta V$,
tính $\Delta Q/\Delta V$ trong mỗi khoảng rồi làm trơn Savitzky–Golay; đoạn giữ thế không đổi (CV) được bỏ. Bin nhỏ
→ chi tiết nhưng nhiễu; bin lớn → trơn nhưng mất đỉnh hẹp. Nên đo ở dòng nhỏ (≤ C/10) để gần cân bằng.

**Điện thế vi phân (DVA)** — $dV/dQ$ theo $Q$. Các đỉnh đánh dấu ranh giới pha; khoảng cách giữa các đỉnh tỉ lệ với
dung lượng của từng điện cực, nên sự dịch chuyển hoặc co lại của chúng giúp tách LLI và LAM ở điện cực dương / âm.

**Contour** dQ/dV theo chu kỳ cho thấy sự tiến hoá của các đỉnh trong quá trình lão hoá.
""", r"""
**Incremental capacity (ICA)** — $dQ/dV$ versus $V$. Each voltage plateau of the charge–discharge curve (two-phase
reaction, phase transition) gives a **peak**; solid-solution regions give broad, low features.

- Peaks shifting over cycles → growing polarisation / resistance.
- Peak area decreasing → loss of active material (LAM) or loss of lithium inventory (LLI).
- Comparing charge and discharge peaks → hysteresis of each reaction.

**Computation:** numerical derivatives of raw data are very noisy, so the app divides the voltage axis into bins
$\Delta V$, computes $\Delta Q/\Delta V$ in each bin and then applies Savitzky–Golay smoothing; constant-voltage
holds are dropped. Small bins → detail but noise; large bins → smooth but narrow peaks are lost. Measure at low
current (≤ C/10) to stay close to equilibrium.

**Differential voltage (DVA)** — $dV/dQ$ versus $Q$. Peaks mark phase boundaries; the distance between peaks scales
with the capacity of each electrode, so their shift or shrinkage helps separate LLI and LAM at the positive /
negative electrode.

The **contour map** of dQ/dV versus cycle shows how the peaks evolve during ageing.
""")
    return [(L("Sạc-xả (GCD)", "Charge–discharge (GCD)"), gcd), ("dQ/dV & dV/dQ", dq)]


def _gcd_refs() -> str:
    return ("I. Bloom et al., *J. Power Sources* 139 (2005) 295 · M. Dubarry, C. Truchot, B. Y. Liaw, "
            "*J. Power Sources* 219 (2012) 204")


# --------------------------------------------------------------------------------------
# GITT
# --------------------------------------------------------------------------------------
def _gitt() -> List[Section]:
    principle = L(r"""
Một chuỗi **xung dòng không đổi** ngắn (thời gian $\tau$, thường 5–30 phút) xen kẽ với **thời gian nghỉ** đủ dài
để thế hồi về cân bằng. Từ mỗi xung:

- $\Delta E_s$: thay đổi của thế cân bằng (thế cuối hai lần nghỉ liên tiếp);
- $\Delta E_t$: thay đổi của thế trong thời gian xung, **không tính** bước nhảy IR;
- $R_{IR} = \Delta V_{IR}/I$: điện trở tức thời (ohm và các quá trình rất nhanh);
- quá thế: thế cuối xung trừ thế cuối lần nghỉ ngay sau đó;
- thế cuối các lần nghỉ tạo thành đường **quasi-OCV**.
""", r"""
A series of short **constant-current pulses** (duration $\tau$, typically 5–30 min) alternates with **rest periods**
long enough for the voltage to return to equilibrium. From each pulse:

- $\Delta E_s$: change of the equilibrium voltage (end of two consecutive rests);
- $\Delta E_t$: voltage change during the pulse, **excluding** the IR jump;
- $R_{IR} = \Delta V_{IR}/I$: instantaneous resistance (ohmic and very fast processes);
- overpotential: voltage at the end of the pulse minus the voltage at the end of the following rest;
- the end-of-rest voltages form the **quasi-OCV** curve.
""")
    wh = L(r"""
Với khuếch tán một chiều và xung ngắn ($\tau \ll L^2/D$):

$$
D=\frac{4}{\pi\tau}\left(\frac{m_B V_M}{M_B S}\right)^2\left(\frac{\Delta E_s}{\Delta E_t}\right)^2
=\frac{4L^2}{\pi\tau}\left(\frac{\Delta E_s}{\Delta E_t}\right)^2
$$

$m_B$, $M_B$, $V_M$: khối lượng, khối lượng mol và thể tích mol của hoạt chất; $S$: diện tích tiếp xúc điện cực –
chất điện giải; $L = m_BV_M/(M_BS)$, hoặc chiều dày điện cực / bán kính hạt.

**Điều kiện áp dụng** (kiểm tra được trong app):

- $E$ theo $\sqrt t$ trong thời gian xung phải **tuyến tính** (đồ thị $\sqrt t$);
- vùng **hai pha** ($\Delta E_s\approx 0$) cho D vô nghĩa: D "giảm mạnh" tại các bình nguyên thế thường là hệ quả
  của chuyển pha chứ không phải khuếch tán chậm;
- D là **hệ số khuếch tán hoá học biểu kiến**; giá trị tuyệt đối phụ thuộc cách chọn $L$ (hoặc $S$), nên so sánh
  giữa các trạng thái / mẫu đáng tin hơn giá trị tuyệt đối.

Cực tiểu của D thường trùng với đỉnh dQ/dV (vùng chuyển pha).
""", r"""
For one-dimensional diffusion and short pulses ($\tau \ll L^2/D$):

$$
D=\frac{4}{\pi\tau}\left(\frac{m_B V_M}{M_B S}\right)^2\left(\frac{\Delta E_s}{\Delta E_t}\right)^2
=\frac{4L^2}{\pi\tau}\left(\frac{\Delta E_s}{\Delta E_t}\right)^2
$$

$m_B$, $M_B$, $V_M$: mass, molar mass and molar volume of the active material; $S$: electrode–electrolyte contact
area; $L = m_BV_M/(M_BS)$, or the electrode thickness / particle radius.

**Conditions** (checkable in the app):

- $E$ versus $\sqrt t$ during the pulse must be **linear** (the $\sqrt t$ plot);
- in **two-phase** regions ($\Delta E_s\approx 0$) D is meaningless: a sharp "drop" of D on voltage plateaus is
  usually a consequence of the phase transition, not of slow diffusion;
- D is an **apparent chemical diffusion coefficient**; its absolute value depends on the choice of $L$ (or $S$), so
  comparisons between states / samples are more reliable than absolute values.

Minima of D often coincide with dQ/dV peaks (phase transitions).
""")
    return [(L("Nguyên lý", "Principle"), principle), ("Weppner–Huggins", wh)]


def _gitt_refs() -> str:
    return "W. Weppner, R. A. Huggins, *J. Electrochem. Soc.* 124 (1977) 1569"


# --------------------------------------------------------------------------------------
# Transference number
# --------------------------------------------------------------------------------------
def _tplus() -> List[Section]:
    bv = L(r"""
Số vận chuyển cation $t_+$ là phần dòng do cation mang. Phép đo trên **tế bào đối xứng** Li | chất điện giải | Li:

1. EIS trước phân cực → điện trở khối $R_b$ và điện trở bề mặt $R_0$ (gồm **cả hai** điện cực).
2. Áp điện thế nhỏ $\Delta V$ (thường 10 mV) và ghi $I(t)$: dòng giảm từ $I_0$ xuống $I_{ss}$ khi gradient nồng
   độ hình thành và anion không còn mang dòng.
3. EIS sau khi đạt trạng thái dừng → $R_{ss}$.

$$
t_+=\frac{I_{ss}\,(\Delta V-I_0R_0)}{I_0\,(\Delta V-I_{ss}R_{ss})}
$$

Khi điện trở bề mặt không đáng kể, công thức trở về tỉ số Evans $t_+ = I_{ss}/I_0$. Vì lớp kép tích điện ở
$t\to0$, $I_0$ đọc trực tiếp từ đường dòng thường không chính xác; nên tính từ EIS: $I_0 = \Delta V/(R_b + R_0)$.
""", r"""
The cation transference number $t_+$ is the fraction of the current carried by the cations. It is measured on a
**symmetric cell** Li | electrolyte | Li:

1. EIS before polarisation → bulk resistance $R_b$ and interfacial resistance $R_0$ (**both** electrodes).
2. Apply a small voltage $\Delta V$ (typically 10 mV) and record $I(t)$: the current decays from $I_0$ to $I_{ss}$
   as the concentration gradient builds up and the anions stop carrying current.
3. EIS after the steady state is reached → $R_{ss}$.

$$
t_+=\frac{I_{ss}\,(\Delta V-I_0R_0)}{I_0\,(\Delta V-I_{ss}R_{ss})}
$$

Without interfacial resistance this reduces to the Evans ratio $t_+ = I_{ss}/I_0$. Because the double layer charges
at $t\to0$, $I_0$ read directly from the current trace is often inaccurate; it is better computed from the EIS:
$I_0 = \Delta V/(R_b + R_0)$.
""")
    notes = L(r"""
- **Giả thiết:** chất điện giải **loãng, lý tưởng**; phân cực nhỏ ($\Delta V \ll RT/F \approx 25.7$ mV) để đáp ứng
  tuyến tính; đạt trạng thái dừng thật (dòng không còn giảm; với polymer có thể mất nhiều giờ).
- Với chất điện giải đậm đặc, kết quả là **tỉ lệ dòng** $\rho_+$ ở trạng thái dừng, không phải $t_+$ theo định nghĩa
  nhiệt động học (Balsara & Newman 2015).
- So sánh $R_0$ và $R_{ss}$ ($\Delta R$ bề mặt): thay đổi lớn cho thấy SEI phát triển trong lúc đo → kết quả kém
  tin cậy.
- Lặp lại trên **nhiều tế bào** (≥ 3) và báo cáo trung bình ± độ lệch chuẩn.
- Giá trị thường được báo cáo: LiPF₆ trong carbonate ≈ 0,2–0,4; PEO–LiTFSI ≈ 0,1–0,3; chất điện giải dẫn đơn ion
  ≳ 0,8.
""", r"""
- **Assumptions:** a **dilute, ideal** electrolyte; a small polarisation ($\Delta V \ll RT/F \approx 25.7$ mV) for a
  linear response; a true steady state (the current no longer decays; polymers may need hours).
- For concentrated electrolytes the result is the steady-state **current fraction** $\rho_+$, not the
  thermodynamic $t_+$ (Balsara & Newman 2015).
- Compare $R_0$ and $R_{ss}$ (interfacial ΔR): a large change means the SEI grew during the measurement → less
  reliable result.
- Repeat on **several cells** (≥ 3) and report mean ± standard deviation.
- Commonly reported values: LiPF₆ in carbonates ≈ 0.2–0.4; PEO–LiTFSI ≈ 0.1–0.3; single-ion conductors ≳ 0.8.
""")
    return [("Bruce–Vincent", bv), (L("Lưu ý thực nghiệm", "Practical notes"), notes)]


def _tplus_refs() -> str:
    return ("J. Evans, C. A. Vincent, P. G. Bruce, *Polymer* 28 (1987) 2324 · P. G. Bruce, C. A. Vincent, "
            "*J. Electroanal. Chem.* 225 (1987) 1 · N. P. Balsara, J. Newman, *J. Electrochem. Soc.* 162 (2015) A2720")


# --------------------------------------------------------------------------------------
# Battery states: SoC, SoE, SoH, HPPC
# --------------------------------------------------------------------------------------
def _state() -> List[Section]:
    soc = L(r"""
**Trạng thái nạp (SoC)** là phần dung lượng còn lại so với một dung lượng tham chiếu $Q_\mathrm{ref}$;
**trạng thái năng lượng (SoE)** là phần năng lượng còn lại so với $E_\mathrm{ref}$. Với dữ liệu phòng thí nghiệm
(cảm biến dòng chính xác), cả hai được tính bằng cách **đếm điện tích và năng lượng** từ một trạng thái ban đầu đã
biết (dòng > 0 khi sạc):

$$
\mathrm{SoC}(t)=\mathrm{SoC}(t_0)+\frac{100}{Q_\mathrm{ref}}\int_{t_0}^{t} I\,\mathrm{d}\tau ,\qquad
\mathrm{SoE}(t)=\mathrm{SoE}(t_0)+\frac{100}{E_\mathrm{ref}}\int_{t_0}^{t} V I\,\mathrm{d}\tau
$$

Tích phân được tính bằng quy tắc hình thang (A·s → mAh, W·s → mWh).

- $Q_\mathrm{ref}$: dung lượng danh định (datasheet) hoặc **dung lượng xả của phép thử dung lượng gần nhất**
  (Ha et al.). SoC chỉ có nghĩa cùng với $Q_\mathrm{ref}$ đã dùng: nếu $Q_\mathrm{ref}$ nhỏ hơn dung lượng thực trao
  đổi, SoC vượt ra ngoài 0–100 %; khi pin già đi mà vẫn dùng $Q_\mathrm{ref}$ cũ, SoC không còn về 100 % khi sạc đầy.
- $E_\mathrm{ref}$: năng lượng xả của phép thử dung lượng, hoặc $Q_\mathrm{ref}\times V_\mathrm{danh\ định}$.
- SoE khác SoC vì năng lượng cuối quá trình xả được giải phóng ở điện áp thấp: ở cùng một thời điểm SoE thường
  nhỏ hơn SoC.
- **Đếm năng lượng** ở hai cực tính cả năng lượng mất khi sạc (quá thế, trễ điện áp), nên qua nhiều chu kỳ sạc–xả
  SoE trôi lên khoảng $(1-\eta_E)$ mỗi chu kỳ ($\eta_E$: hiệu suất năng lượng); cách này hợp với phép thử chỉ có xả
  (thử dung lượng, HPPC). App mặc định đọc **SoE từ SoC** trên đường xả tham chiếu (phần năng lượng còn lại của lần
  xả chậm ở cùng SoC, hoặc của đường OCV từ HPPC): $\mathrm{SoE}=f(\mathrm{SoC})$, không bị trôi.
- Sai số của cảm biến dòng **tích luỹ** theo thời gian; trong hệ quản lý pin (BMS) SoC được hiệu chỉnh bằng OCV
  hoặc bộ lọc Kalman. Ở đây dữ liệu là của máy đo phòng thí nghiệm nên đếm điện tích là đủ.
""", r"""
The **state of charge (SoC)** is the remaining capacity relative to a reference capacity $Q_\mathrm{ref}$; the
**state of energy (SoE)** is the remaining energy relative to $E_\mathrm{ref}$. With laboratory data (accurate current
sensors) both are obtained by **counting charge and energy** from a known initial state (current > 0 on charge):

$$
\mathrm{SoC}(t)=\mathrm{SoC}(t_0)+\frac{100}{Q_\mathrm{ref}}\int_{t_0}^{t} I\,\mathrm{d}\tau ,\qquad
\mathrm{SoE}(t)=\mathrm{SoE}(t_0)+\frac{100}{E_\mathrm{ref}}\int_{t_0}^{t} V I\,\mathrm{d}\tau
$$

The integrals use the trapezoidal rule (A·s → mAh, W·s → mWh).

- $Q_\mathrm{ref}$: the nominal (datasheet) capacity or **the discharge capacity of the latest capacity test** (Ha et
  al.). A SoC only has a meaning together with the $Q_\mathrm{ref}$ used: if $Q_\mathrm{ref}$ is smaller than the
  capacity actually exchanged, the SoC leaves 0–100 %; when the cell ages and the old $Q_\mathrm{ref}$ is kept, a full
  charge no longer reaches 100 %.
- $E_\mathrm{ref}$: the discharge energy of the capacity test, or $Q_\mathrm{ref}\times V_\mathrm{nominal}$.
- SoE differs from SoC because the last part of a discharge delivers its charge at a low voltage: at the same time
  the SoE is usually lower than the SoC.
- **Energy counting** at the terminals includes the energy lost on charge (overpotentials, voltage hysteresis), so
  over many charge–discharge cycles the SoE drifts up by about $(1-\eta_E)$ per cycle ($\eta_E$: energy
  efficiency); it suits discharge-only tests (capacity test, HPPC). By default the app reads the **SoE from the SoC**
  on a reference discharge (the energy still to come from a slow discharge at the same SoC, or from the OCV of an
  HPPC test): $\mathrm{SoE}=f(\mathrm{SoC})$, which does not drift.
- Current-sensor errors **accumulate** over time; a battery management system (BMS) corrects the SoC with the OCV or
  a Kalman filter. Laboratory cyclers are accurate enough for counting alone.
""")
    ocv = L(r"""
Khi điểm đầu không phải pin đầy (100 %) hay rỗng (0 %), $\mathrm{SoC}(t_0)$ được **tra từ đường OCV** bằng điện áp
nghỉ ở điểm đầu. Có hai cách dựng đường OCV (Ha et al., Module 3):

1. **Pseudo-OCV** – điện áp của một lần xả rất chậm (C/20, C/40) theo SoC; xả càng chậm, sụt áp IR càng nhỏ.
   SoE của mỗi điểm là phần năng lượng còn lại của chính lần xả đó.
2. **Điểm nghỉ HPPC** – điện áp cuối các lần nghỉ dài (≥ 1 h) trước mỗi chuỗi xung; mỗi điểm cần một lần nghỉ dài.

Tra OCV chỉ tin cậy khi điểm đầu thực sự ở trạng thái nghỉ và đường OCV **dốc đủ**: với LFP (OCV gần như phẳng) một
sai số vài mV làm lệch SoC rất nhiều.

App mặc định: bắt đầu bằng sạc → SoC₀ = 0 %, bắt đầu bằng xả → SoC₀ = 100 %, như các phép thử bắt đầu từ pin rỗng
hay đầy; mọi giá trị đều sửa được trong bảng.
""", r"""
When the first point is neither a full (100 %) nor an empty (0 %) cell, $\mathrm{SoC}(t_0)$ is **looked up on an
OCV curve** with the rest voltage of the first point. Two OCV curves can be built (Ha et al., Module 3):

1. **Pseudo-OCV** – the voltage of a very slow discharge (C/20, C/40) versus SoC; the slower, the smaller the IR
   drop. The SoE of each point is the energy still to be delivered by that discharge.
2. **HPPC rest points** – the voltage at the end of the long rests (≥ 1 h) before each pulse sequence; every point
   costs one long rest.

The look-up is only reliable when the first point is truly at rest and the OCV is **steep enough**: with LFP (an
almost flat OCV) an error of a few mV moves the SoC a lot.

Default in the app: a test that starts with a charge → SoC₀ = 0 %, with a discharge → SoC₀ = 100 %, as for tests that
start from an empty or a full cell; every value can be edited in the table.
""")
    soh = L(r"""
**Trạng thái sức khoẻ (SoH)** so sánh pin ở chu kỳ $n$ với pin ban đầu (hoặc với giá trị danh định):

$$
\mathrm{SoH}_Q=\frac{Q_{\mathrm{dis},n}}{Q_\mathrm{ref}}\times 100,\qquad
\mathrm{SoH}_E=\frac{E_{\mathrm{dis},n}}{E_\mathrm{ref}}\times 100,\qquad
Q_\mathrm{fade}=100-\mathrm{SoH}_Q,\quad E_\mathrm{fade}=100-\mathrm{SoH}_E
$$

Theo điện trở DC $R_n$ (bước nhảy điện áp khi bắt đầu xả chia cho dòng xả):

$$
R_\mathrm{increase}=\left(\frac{R_n}{R_\mathrm{ref}}-1\right)\times 100,\qquad
\mathrm{SoH}_R=\frac{R_\mathrm{EOL}-R_n}{R_\mathrm{EOL}-R_\mathrm{ref}}\times 100,\quad R_\mathrm{EOL}=k\,R_\mathrm{ref}
$$

($k = 2$ là quy ước phổ biến: hết tuổi thọ khi điện trở tăng gấp đôi).

**Hết tuổi thọ (EOL)**: chu kỳ mà $\mathrm{SoH}_Q$ chạm ngưỡng (80 % theo quy ước cũ của USABC, 70 % thường dùng cho
xe điện hiện nay), nội suy giữa hai chu kỳ hai bên. Nếu chưa chạm, app ngoại suy tuyến tính từ các chu kỳ cuối; đó
chỉ là ước lượng, vì suy giảm thường tăng tốc ("knee") về cuối đời pin.

SoH phụ thuộc điều kiện đo: dung lượng ở C-rate và nhiệt độ khác nhau không so sánh trực tiếp được; nên dùng các
phép thử chuẩn (reference performance tests) lặp lại định kỳ.
""", r"""
The **state of health (SoH)** compares the cell at cycle $n$ with the fresh cell (or with a nominal value):

$$
\mathrm{SoH}_Q=\frac{Q_{\mathrm{dis},n}}{Q_\mathrm{ref}}\times 100,\qquad
\mathrm{SoH}_E=\frac{E_{\mathrm{dis},n}}{E_\mathrm{ref}}\times 100,\qquad
Q_\mathrm{fade}=100-\mathrm{SoH}_Q,\quad E_\mathrm{fade}=100-\mathrm{SoH}_E
$$

From the DC resistance $R_n$ (voltage jump at the start of the discharge divided by the discharge current):

$$
R_\mathrm{increase}=\left(\frac{R_n}{R_\mathrm{ref}}-1\right)\times 100,\qquad
\mathrm{SoH}_R=\frac{R_\mathrm{EOL}-R_n}{R_\mathrm{EOL}-R_\mathrm{ref}}\times 100,\quad R_\mathrm{EOL}=k\,R_\mathrm{ref}
$$

($k = 2$ is a common convention: end of life when the resistance has doubled).

**End of life (EOL)**: the cycle at which $\mathrm{SoH}_Q$ reaches the threshold (80 % in the original USABC
criterion, 70 % now common for electric vehicles), interpolated between the two cycles around it. If it has not been
reached, the app extrapolates a straight line through the last cycles; this is only an estimate, because fading
often accelerates (a "knee") towards the end of life.

The SoH depends on the test conditions: capacities at other C-rates or temperatures are not directly comparable;
periodic reference performance tests are the standard.
""")
    hppc = L(r"""
**HPPC** (hybrid pulse power characterisation): ở mỗi mức SoC (thường mỗi 10 %), sau một lần nghỉ dài, pin nhận một
xung xả ngắn (10–30 s), nghỉ, rồi một xung sạc. Với mỗi xung (Ha et al., Module 4):

$$
R_0=\frac{|V_1-V_0|}{|I_1-I_0|}
$$

$V_0, I_0$: điểm cuối trước bước dòng; $V_1, I_1$: điểm đầu sau bước. $R_0$ là điện trở ohm (điện tử + ion); cần ghi
điểm ≤ 0,1 s, nếu không $R_0$ gồm thêm phần truyền điện tích. Điện trở sau $t$ giây
$R_t=|V(t)-V_0|/|I|$ (DCIR 10 s) gồm thêm truyền điện tích và một phần khuếch tán.

**Công suất khả dụng** trong giới hạn điện áp $V_\mathrm{min}$, $V_\mathrm{max}$ (mô hình chỉ có $R_0$):

$$
P_\mathrm{dis}=\frac{V_\mathrm{min}(V_0-V_\mathrm{min})}{R_0},\qquad
P_\mathrm{ch}=\frac{V_\mathrm{max}(V_\mathrm{max}-V_0)}{R_0}
$$

SoC tại mỗi xung được tính bằng đếm điện tích từ SoC₀ (mặc định 100 %, pin đầy). Điện áp cuối các lần nghỉ dài cho
**điểm OCV** theo SoC.
""", r"""
**HPPC** (hybrid pulse power characterisation): at each SoC level (usually every 10 %), after a long rest, the cell
receives a short discharge pulse (10–30 s), a rest and a charge pulse. For each pulse (Ha et al., Module 4):

$$
R_0=\frac{|V_1-V_0|}{|I_1-I_0|}
$$

$V_0, I_0$: last point before the current step; $V_1, I_1$: first point after it. $R_0$ is the ohmic resistance
(electronic + ionic); it needs sampling at ≤ 0.1 s, otherwise $R_0$ includes part of the charge transfer. The
resistance after $t$ seconds $R_t=|V(t)-V_0|/|I|$ (10 s DCIR) also includes charge transfer and part of the
diffusion.

**Available power** within the voltage limits $V_\mathrm{min}$, $V_\mathrm{max}$ (model with $R_0$ only):

$$
P_\mathrm{dis}=\frac{V_\mathrm{min}(V_0-V_\mathrm{min})}{R_0},\qquad
P_\mathrm{ch}=\frac{V_\mathrm{max}(V_\mathrm{max}-V_0)}{R_0}
$$

The SoC at each pulse is obtained by counting charge from SoC₀ (100 %, a full cell, by default). The voltages at the
end of the long rests give **OCV points** versus SoC.
""")
    return [("SoC & SoE", soc), (L("SoC ban đầu & OCV", "Initial SoC & OCV"), ocv), ("SoH", soh), ("HPPC", hppc)]


def _state_refs() -> str:
    return ("S. Ha, G. Pozzato, S. Onori, *J. Solid State Electrochem.* 28 (2024) 1131 · G. L. Plett, *Battery "
            "Management Systems*, Vol. 1–2, Artech House (2015) · M. Berecibar et al., *Renew. Sustain. Energy Rev.* "
            "56 (2016) 572 · A. Barai et al., *J. Power Sources* 295 (2015) 99 · Idaho National Laboratory, *Battery "
            "Test Manual for Electric Vehicles*, INL/EXT-15-34184 (2015)")


TOPICS: Dict[str, Tuple[Callable[[], List[Section]], Callable[[], str]]] = {
    "data": (_data, _data_refs),
    "eis": (_eis, _eis_refs),
    "cv": (_cv, _cv_refs),
    "lsv": (_lsv, _lsv_refs),
    "tafel": (_tafel, _tafel_refs),
    "gcd": (_gcd, _gcd_refs),
    "gitt": (_gitt, _gitt_refs),
    "tplus": (_tplus, _tplus_refs),
    "state": (_state, _state_refs),
}


def sections(topic: str) -> List[Section]:
    return TOPICS[topic][0]()


def references(topic: str) -> str:
    return TOPICS[topic][1]()
