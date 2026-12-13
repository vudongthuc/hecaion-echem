# -*- coding: utf-8 -*-
"""English translations of the Vietnamese UI text.

Keys are the exact Vietnamese strings used in the code. `tests/test_i18n.py` checks that every Vietnamese
string in the app has an entry here (run `.venv/bin/python tests/extract_vi_strings.py` to list them).
EN_TEMPLATES translate f-strings: `{}` marks the variable parts, in the same order on both sides
(use `{0}`, `{1}` ... on the English side to reorder them).
"""

EN = {
    # ---------------- app / navigation ----------------
    'Bắt đầu': 'Getting started',
    'Phân tích': 'Analysis',
    'Trang chủ': 'Home',
    'Nhập & quản lý dữ liệu': 'Import & manage data',
    'Sạc-xả (GCD) & dQ/dV': 'Charge–discharge (GCD) & dQ/dV',
    'Số vận chuyển t⁺': 'Transference number t⁺',

    # ---------------- common / sidebar ----------------
    'Không đủ điểm trong khoảng tần số đã chọn.': 'Not enough points in the chosen frequency range.',
    'Chọn các bộ dữ liệu': 'Select datasets',
    'Font chữ': 'Font',
    'Cỡ chữ': 'Font size',
    'Độ dày đường': 'Line width',
    'Cỡ điểm': 'Marker size',
    'Bảng màu chuỗi': 'Series palette',
    'Dải màu gradient': 'Gradient color scale',
    'Dải màu contour': 'Contour color scale',
    'Vạch chia': 'Ticks',
    'Hiện lưới': 'Show grid',
    'Chiều cao đồ thị (px)': 'Plot height (px)',
    'Điện cực so sánh (nhãn trục)': 'Reference electrode (axis label)',
    'Định dạng (nút :material/photo_camera: trên đồ thị)': 'Format (:material/photo_camera: button on each plot)',
    'Độ phân giải (× kích thước)': 'Resolution (× size)',
    'Bấm biểu tượng :material/photo_camera: (Download plot) ở góc trên-phải mỗi đồ thị để lưu ảnh.':
        'Click the :material/photo_camera: icon (Download plot) at the top right of each plot to save the image.',
    'Mở workspace (.zip)': 'Open workspace (.zip)',
    'Gradient: màu chuyển dần theo thứ tự (hợp với chu kỳ, SOC...).':
        'Gradient: colors change gradually with order (good for cycles, SOC...).',
    '4 ≈ 300 dpi cho hình rộng ~8 cm khi in.': '4 ≈ 300 dpi for a figure ~8 cm wide in print.',
    'Nạp workspace': 'Load workspace',
    'Đăng nhập': 'Sign in',
    'Mật khẩu': 'Password',
    'Vào app': 'Enter',
    'Sai mật khẩu.': 'Wrong password.',
    'App này được bảo vệ bằng mật khẩu của nhóm.': 'This app is protected by a group password.',

    # ---------------- CV ----------------
    'Đơn vị dòng': 'Current unit',
    'Quét thế vòng (CV)': 'Cyclic voltammetry (CV)',
    'Tự tách chu kỳ theo điểm đảo chiều': 'Split cycles at vertex potentials',
    'Chu kỳ': 'Cycle',
    'Chú thích': 'Legend',
    'Tự tách chu kỳ': 'Auto-split cycles',
    'Cửa sổ tìm đỉnh anot (V)': 'Anodic peak search window (V)',
    'Cửa sổ tìm đỉnh catot (V)': 'Cathodic peak search window (V)',
    'Chu kỳ hiển thị': 'Cycles shown',
    'Các đường CV ở các tốc độ quét khác nhau': 'CV curves at different scan rates',
    'Kiểm tra tốc độ quét (mV/s) của từng file:': 'Check the scan rate (mV/s) of each file:',
    'Chu kỳ dùng để phân tích': 'Cycle used for analysis',
    'Cửa sổ đỉnh anot (V)': 'Anodic peak window (V)',
    'Cửa sổ đỉnh catot (V)': 'Cathodic peak window (V)',
    'Đường CV': 'CV curves',
    'Phân tích đỉnh theo chu kỳ': 'Peak analysis per cycle',
    'Nhiều tốc độ quét (D, b-value, Dunn)': 'Multiple scan rates (D, b-value, Dunn)',
    'Dùng khi file không có cột chu kỳ hoặc cột chu kỳ của máy đo không như mong muốn.':
        "Use when the file has no cycle column or the instrument's cycle numbering is not what you want.",
    'ΔEp nhỏ (~59/n mV) và |ipa/ipc| ≈ 1 → phản ứng thuận nghịch. ΔEp tăng theo chu kỳ → phân cực/điện trở tăng.':
        'Small ΔEp (~59/n mV) and |ipa/ipc| ≈ 1 → reversible reaction. ΔEp growing with cycling → increasing '
        'polarization/resistance.',
    'Cần ít nhất 2 đường CV ở các tốc độ quét khác nhau.': 'At least 2 CV curves at different scan rates are needed.',
    'Bộ dữ liệu': 'Dataset',
    'Hãy nhập tốc độ quét > 0 cho mọi đường.': 'Enter a scan rate > 0 for every curve.',
    'Nên bỏ chu kỳ 1 (hình thành SEI/hoạt hoá).': 'Better to skip cycle 1 (SEI formation/activation).',
    '**Randles–Sevcik:** $i_p = 0.4463\\,nFAC\\sqrt{nFvD/RT}$  (≈ $2.69\\times10^5\\,n^{3/2}AC\\,D^{1/2}v^{1/2}$ ở 25 °C)':
        '**Randles–Sevcik:** $i_p = 0.4463\\,nFAC\\sqrt{nFvD/RT}$  (≈ $2.69\\times10^5\\,n^{3/2}AC\\,D^{1/2}v^{1/2}$ '
        'at 25 °C)',
    'n (số e⁻)': 'n (number of e⁻)',
    'Ép đường thẳng qua gốc': 'Force fit through the origin',
    '**b-value:** $i_p = a\\,v^b$  (b ≈ 0.5: khuếch tán; b ≈ 1: điện dung/bề mặt)':
        '**b-value:** $i_p = a\\,v^b$  (b ≈ 0.5: diffusion-controlled; b ≈ 1: capacitive/surface)',
    '**Phương pháp Dunn:** $i(V) = k_1 v + k_2 v^{1/2}$ → phần điện dung $k_1 v$':
        '**Dunn method:** $i(V) = k_1 v + k_2 v^{1/2}$ → capacitive part $k_1 v$',
    'Tốc độ quét hiển thị': 'Scan rate shown',
    'Đóng góp (%)': 'Contribution (%)',
    'Nồng độ ion Li trong vật liệu (vd. LiFePO₄ ≈ 0.0228 mol/cm³).':
        'Li-ion concentration in the material (e.g. LiFePO₄ ≈ 0.0228 mol/cm³).',
    'Điện dung (%)': 'Capacitive (%)',
    'Khuếch tán (%)': 'Diffusion (%)',
    'Đỉnh': 'Peaks',
    'Nhánh': 'Branch',
    'Tổng': 'Total',
    'Điện dung (k₁v)': 'Capacitive (k₁v)',
    'Điện dung': 'Capacitive',
    'Khuếch tán': 'Diffusion',
    'Tên': 'Name',
    'Nhãn': 'Label',
    'Anot': 'Anodic',
    'Xung': 'Pulse',
    'Catot': 'Cathodic',

    # ---------------- data import ----------------
    'Nhiệt độ (°C)': 'Temperature (°C)',
    'Thời gian (h)': 'Time (h)',
    'Điện thế (V)': 'Potential (V)',
    'Tốc độ quét (mV/s)': 'Scan rate (mV/s)',
    'Mẫu số': 'Sample no.',
    'Mẫu EIS-Li//NCM811': 'Sample EIS-Li//NCM811',
    'Mẫu Tafel-Li//Li': 'Sample Tafel-Li//Li',
    'Mẫu EIS trước': 'Sample EIS before',
    'Mẫu EIS sau': 'Sample EIS after',
    'Mẫu CA': 'Sample CA',
    '(tự nhập)': '(custom)',
    '##### ③ Gán cột & đơn vị': '##### ③ Map columns & units',
    '##### ④ Thông tin bổ sung': '##### ④ Additional information',
    'Kiểm tra/sửa tên và giá trị nhãn cho từng file (giá trị được đoán từ số trong tên file):':
        'Check/edit the name and label value of each file (the value is guessed from the number in the file '
        'name):',
    '##### Xem chi tiết một bộ dữ liệu': '##### Inspect a dataset',
    'Nhập file đo': 'Import measurement files',
    '① Loại phép đo': '① Measurement type',
    '② Chọn file đo (có thể chọn nhiều file cùng định dạng)':
        '② Choose measurement files (several files of the same format are allowed)',
    'Hỗ trợ: .csv .txt .tsv .dat .mpt (EC-Lab) .dta (Gamry) .xlsx/.xls (Neware, Landt, Arbin...). Có thể thử với '
    'các file trong thư mục `sample_data/` của app.':
        "Supported: .csv .txt .tsv .dat .mpt (EC-Lab) .dta (Gamry) .xlsx/.xls (Neware, Landt, Arbin...). You can "
        "try the files in the app's `sample_data/` folder.",
    'Sheet chứa dữ liệu': 'Sheet with the data',
    'Đang đọc file...': 'Reading files...',
    'Xem dữ liệu thô (30 dòng đầu)': 'Raw data (first 30 rows)',
    'Tên nhãn (dùng cho contour/so sánh)': 'Label name (for contour/comparison)',
    'Tên bộ dữ liệu': 'Dataset name',
    'Giá trị nhãn': 'Label value',
    'Workspace trống.': 'The workspace is empty.',
    "Cột phần ảo đang là **−Z''** (giá trị dương cho cung điện dung)":
        "The imaginary column is **−Z''** (positive for capacitive arcs)",
    'Đảo dấu dòng điện (nếu máy đo quy ước dòng xả/khử là dương)':
        'Flip the current sign (if the instrument reports discharge/reduction current as positive)',
    'Giá trị': 'Value',
    'Diện tích điện cực (cm²)': 'Electrode area (cm²)',
    'Khối lượng hoạt chất (mg)': 'Active mass (mg)',
    'Chiều dài khuếch tán L (µm)': 'Diffusion length L (µm)',
    '**Dữ liệu chuẩn hoá (file đầu)**': '**Standardized data (first file)**',
    'Chọn': 'Select',
    'Loại': 'Type',
    'Số điểm': 'Points',
    'Khối lượng (mg)': 'Mass (mg)',
    'Diện tích (cm²)': 'Area (cm²)',
    'Nguồn': 'Source',
    "; dấu thập phân ','": "; decimal comma ','",
    'Đơn vị': 'Unit',
    'Để 0 nếu không dùng.': 'Leave 0 if not used.',
    'Bán kính hạt hoặc độ dày điện cực; có thể đổi lại trong trang GITT.':
        'Particle radius or electrode thickness; can be changed on the GITT page.',
    'Đã thêm: ': 'Added: ',

    # ---------------- EIS / DRT ----------------
    'Nhân diện tích (Ω·cm²)': 'Multiply by area (Ω·cm²)',
    'Chú thích theo': 'Legend by',
    'Đánh dấu các thập phân tần số': 'Mark frequency decades',
    'Trục 1:1': '1:1 axes',
    'Ngưỡng μ (Schönleber)': 'μ threshold (Schönleber)',
    'Thêm cảm kháng L': 'Add inductance L',
    'Thêm tụ nối tiếp (đuôi khuếch tán)': 'Add series capacitor (diffusion tail)',
    'Số phần tử RC (M)': 'Number of RC elements (M)',
    'Sai lệch lớn nhất': 'Max. residual',
    'λ (điều chuẩn)': 'λ (regularization)',
    'Bậc đạo hàm phạt': 'Penalty derivative order',
    'Hệ số FWHM của RBF': 'RBF FWHM coefficient',
    'Số điểm τ / thập phân': 'τ points per decade',
    'Trọng số': 'Weighting',
    'Có cảm kháng L': 'Include inductance L',
    'Mô hình: Z(ω) = R∞ + jωL + ∫ γ(ln τ)/(1 + jωτ) d ln τ, giải bằng điều chuẩn Tikhonov + ràng buộc γ ≥ 0 '
    '(hàm cơ sở Gauss). Diện tích dưới đỉnh γ–ln τ = điện trở phân cực của quá trình đó.':
        'Model: Z(ω) = R∞ + jωL + ∫ γ(ln τ)/(1 + jωτ) d ln τ, solved by Tikhonov regularization with γ ≥ 0 '
        '(Gaussian basis functions). The area under a γ–ln τ peak = polarization resistance of that process.',
    'Dữ liệu dùng': 'Data used',
    'Trục x': 'x axis',
    'Tính DRT cho một chuỗi phổ (theo SOC, chu kỳ, nhiệt độ, thời gian...) trên cùng lưới τ rồi vẽ bản đồ contour: '
    'trục x = τ (hoặc f), trục y = giá trị nhãn, màu = γ.':
        'Compute the DRT of a series of spectra (vs SOC, cycle, temperature, time...) on a common τ grid and draw '
        'a contour map: x axis = τ (or f), y axis = label value, color = γ.',
    'Các phổ trong chuỗi': 'Spectra in the series',
    'Kiểu': 'Plot type',
    'Chuẩn hoá mỗi phổ về max = 1': 'Normalize each spectrum to max = 1',
    'Số mức contour': 'Contour levels',
    'Đánh dấu đỉnh': 'Mark peaks',
    'Trục y theo giá trị nhãn': 'y axis = label value',
    'Thứ tự phổ': 'Spectrum index',
    'Fit mạch tương đương': 'Equivalent-circuit fit',
    'Kiểm tra Kramers–Kronig': 'Kramers–Kronig test',
    'Bản đồ DRT (contour)': 'DRT map (contour)',
    'Bảng giá trị đặc trưng': 'Characteristic values',
    'Mạch mẫu': 'Preset circuit',
    'Biểu thức mạch': 'Circuit string',
    'Khoảng tần số dùng để fit (log₁₀ Hz)': 'Frequency range for fitting (log₁₀ Hz)',
    'Bấm **Fit** để khớp mạch. Ước lượng ban đầu được tính tự động từ các cung trên phổ.':
        'Click **Fit** to fit the circuit. Initial guesses are estimated automatically from the arcs of the '
        'spectrum.',
    'Sai lệch (% |Z|)': 'Residual (% |Z|)',
    'Các phổ cần fit': 'Spectra to fit',
    'Fit nối tiếp (dùng kết quả phổ trước làm giá trị ban đầu)':
        'Sequential fit (use the previous result as the initial guess)',
    '< 1% thường được coi là dữ liệu tuân thủ K-K tốt.': '< 1% is usually considered good K-K compliance.',
    'Dữ liệu tuân thủ tốt quan hệ Kramers–Kronig (tuyến tính, nhân quả, ổn định).':
        'The data comply well with the Kramers–Kronig relations (linear, causal, stable).',
    'Nhỏ → hàm cơ sở rộng (trơn hơn). DRTtools mặc định 0.5.':
        'Small → wider basis functions (smoother). DRTtools default: 0.5.',
    'Độ nổi bật tối thiểu của đỉnh (% max)': 'Min. peak prominence (% of max)',
    'Cần ít nhất 2 phổ.': 'At least 2 spectra are needed.',
    'Đang tính DRT cho cả chuỗi...': 'Computing the DRT of the whole series...',
    'Độ lệch giữa các đường (waterfall)': 'Offset between curves (waterfall)',
    "Nối tiếp: '-' ; song song: p(A,B). Phần tử: R, C, L, CPE, W, Wo, Ws + chỉ số.":
        "Series: '-' ; parallel: p(A,B). Elements: R, C, L, CPE, W, Wo, Ws + index.",
    'Tham số': 'Parameter',
    'Giá trị ban đầu': 'Initial value',
    'Cố định': 'Fixed',
    'Đang fit...': 'Fitting...',
    '**Điện dung hiệu dụng (Brug) & tần số đặc trưng**': '**Effective capacitance (Brug) & characteristic frequency**',
    'Tham số cần vẽ': 'Parameters to plot',
    'Trục y log': 'Log y axis',
    'Sai lệch vừa phải – kiểm tra vùng tần số có sai lệch lớn (thường là tần số rất thấp/cao).':
        'Moderate residuals – check the frequency range with large deviations (usually very low/high '
        'frequencies).',
    'Sai lệch lớn – dữ liệu có thể bị trôi (không ổn định) hoặc nhiễu; cân nhắc loại bỏ các điểm đó.':
        'Large residuals – the data may drift (non-stationary) or be noisy; consider removing those points.',
    'Kết quả quét λ': 'λ scan results',
    'λ gợi ý = điểm cực tiểu của Re-Im discrepancy (Saccoccio et al., 2014).':
        'Suggested λ = minimum of the Re-Im discrepancy (Saccoccio et al., 2014).',
    'R_s – cắt trục thực tần số cao (Ω)': 'R_s – high-frequency real-axis intercept (Ω)',
    "Z' tại f min (Ω)": "Z' at f min (Ω)",
    'Sai số (%)': 'Error (%)',
    ':material/check_circle: hội tụ': ':material/check_circle: converged',
    'Không': 'None',
    'Chỉ Re': 'Re only',
    'Chỉ Im': 'Im only',
    '1/|Z| (khuyên dùng)': '1/|Z| (recommended)',
    'Bằng nhau': 'Unit weights',
    'lỗi': 'error',
    'Cặp': 'Pair',

    # ---------------- GCD / dQ/dV ----------------
    'Chuẩn hoá dung lượng': 'Capacity normalization',
    'Sạc': 'Charge',
    'Xả': 'Discharge',
    'Nghỉ': 'Rest',
    'sạc': 'charge',
    'xả': 'discharge',
    'Sạc-xả': 'Charge–discharge',
    'sạc-xả': 'charge–discharge',
    'chu kỳ': 'cycle',
    'Sạc-xả dòng không đổi (GCD) & dQ/dV': 'Galvanostatic charge–discharge (GCD) & dQ/dV',
    'Hiển thị': 'Show',
    'Kiểu đường xả': 'Discharge line style',
    'Chu kỳ tham chiếu (tính duy trì)': 'Reference cycle (for retention)',
    'Q sạc (mAh/g)': 'Q charge (mAh/g)',
    'Q sạc (mAh)': 'Q charge (mAh)',
    'Q xả (mAh/g)': 'Q discharge (mAh/g)',
    'Q xả (mAh)': 'Q discharge (mAh)',
    'Giới hạn trục CE (%)': 'CE axis range (%)',
    'Vẽ thêm duy trì dung lượng (%)': 'Also plot capacity retention (%)',
    'Số chu kỳ': 'Cycle number',
    'Cửa sổ làm trơn Savitzky–Golay (điểm)': 'Savitzky–Golay smoothing window (points)',
    'Bậc đa thức SG': 'SG polynomial order',
    'Bỏ đoạn thế không đổi (CV)': 'Drop constant-voltage (CV) steps',
    'Bỏ N điểm đầu mỗi nhánh': 'Skip the first N points of each branch',
    'Ghép với đường sạc-xả (chung trục V)': 'Combine with charge–discharge curves (shared V axis)',
    'Bản đồ dQ/dV: trục x = điện áp, trục y = số chu kỳ, màu = dQ/dV. Nhánh xả âm, nhánh sạc dương (khi vẽ cả hai '
    'dùng dải màu phân kỳ, ví dụ RdBu).':
        'dQ/dV map: x axis = voltage, y axis = cycle number, color = dQ/dV. The discharge branch is negative, the '
        'charge branch positive (when both are drawn, use a diverging color scale such as RdBu).',
    'Khoảng chu kỳ': 'Cycle range',
    'Cắt thang màu tại phân vị (%)': 'Clip color scale at percentile (%)',
    'Dải màu': 'Color scale',
    'Làm trơn SG': 'SG smoothing',
    'Giới hạn |dV/dQ| (0 = tự động)': '|dV/dQ| limit (0 = auto)',
    'dV/dQ hữu ích để tách đóng góp của điện cực âm/dương trong pin toàn phần (vị trí đỉnh theo dung lượng dịch '
    'chuyển khi mất Li hoạt động / mất vật liệu hoạt động).':
        'dV/dQ helps separate the contributions of the negative and positive electrodes in a full cell (peak '
        'positions in capacity shift with loss of lithium inventory / loss of active material).',
    'Dòng dương là': 'Positive current is',
    'Dùng cột chu kỳ': 'Use cycle column',
    'Dùng cột dung lượng': 'Use capacity column',
    'Chưa có khối lượng → hiển thị theo mAh.': 'No mass given → showing mAh.',
    'Chưa có diện tích → hiển thị theo mAh.': 'No area given → showing mAh.',
    'Đường sạc-xả': 'Charge–discharge curves',
    'Hiệu năng theo chu kỳ': 'Cycling performance',
    'Bản đồ dQ/dV (contour)': 'dQ/dV map (contour)',
    'Không có chu kỳ hoàn chỉnh.': 'No complete cycle found.',
    'Hiệu suất Coulomb (%)': 'Coulombic efficiency (%)',
    'Điện áp trung bình (V)': 'Average voltage (V)',
    'Dung lượng lý thuyết để tính C-rate (mAh/g, 0 = bỏ qua)': 'Theoretical capacity for C-rate (mAh/g, 0 = skip)',
    'Dung lượng xả': 'Discharge capacity',
    'Bước điện áp ΔV (mV)': 'Voltage step ΔV (mV)',
    '0 = không làm trơn. Cửa sổ lớn → trơn hơn nhưng đỉnh thấp/rộng hơn.':
        '0 = no smoothing. Larger window → smoother, but lower and broader peaks.',
    'Loại bước nhảy IR ngay khi đổi dòng.': 'Removes the IR jump right after the current changes.',
    'Ngưỡng đỉnh (% max)': 'Peak threshold (% of max)',
    '**Các đỉnh dQ/dV**': '**dQ/dV peaks**',
    '**Theo dõi vị trí đỉnh theo chu kỳ** (chọn nhiều chu kỳ hơn để thấy xu hướng)':
        '**Peak position vs cycle** (select more cycles to see the trend)',
    'Cần ít nhất 2 chu kỳ.': 'At least 2 cycles are needed.',
    'Giảm ảnh hưởng của các gai nhiễu lên thang màu.': 'Reduces the effect of noise spikes on the color scale.',
    '(theo cài đặt)': '(from settings)',
    'Đang tính dQ/dV cho các chu kỳ...': 'Computing dQ/dV for the cycles...',
    'Không tính được dQ/dV.': 'Could not compute dQ/dV.',
    'Mặc định dung lượng được tích phân từ dòng điện (đáng tin cậy nhất).':
        'By default the capacity is integrated from the current (most reliable).',
    'Duy trì dung lượng (%)': 'Capacity retention (%)',
    '<i>V</i><sub>đỉnh</sub> (V)': '<i>V</i><sub>peak</sub> (V)',
    'Vẽ |dQ/dV| (đỉnh xả hiện màu nóng)': 'Plot |dQ/dV| (discharge peaks in warm colors)',
    'V sạc TB': 'Mean V charge',
    'V xả TB': 'Mean V discharge',
    'Duy trì (%)': 'Retention (%)',
    'Hiệu suất năng lượng (%)': 'Energy efficiency (%)',
    'C-rate xả': 'Discharge C-rate',
    'V đỉnh (V)': 'V peak (V)',
    'Sạc + xả': 'Charge + discharge',
    'Liền': 'Solid',
    'Nét đứt': 'Dashed',
    'V sạc TB (V)': 'Mean V charge (V)',
    'V xả TB (V)': 'Mean V discharge (V)',
    'I xả (mA)': 'I discharge (mA)',
    'I sạc (mA)': 'I charge (mA)',
    'E sạc (mWh)': 'E charge (mWh)',
    'E xả (mWh)': 'E discharge (mWh)',
    'ΔV trễ (V)': 'ΔV hysteresis (V)',
    'E xả (Wh/kg)': 'E discharge (Wh/kg)',
    'Q xả (mAh/cm²)': 'Q discharge (mAh/cm²)',
    'Bắt đầu (s)': 'Start (s)',
    'Thời lượng (s)': 'Duration (s)',
    'I trung bình (mA)': 'Mean I (mA)',
    'V trung bình (V)': 'Mean V (V)',
    'V đầu (V)': 'V start (V)',
    'V cuối (V)': 'V end (V)',
    'sac': 'chg',
    'xa': 'dis',

    # ---------------- GITT ----------------
    'GITT – hệ số khuếch tán': 'GITT – diffusion coefficient',
    r"$D = \dfrac{4}{\pi\tau}\left(\dfrac{m_B V_M}{M_B S}\right)^2"
    r"\left(\dfrac{\Delta E_s}{\Delta E_t}\right)^2$"
    r"  (Weppner–Huggins, điều kiện $\tau \ll L^2/D$)":
        r"$D = \dfrac{4}{\pi\tau}\left(\dfrac{m_B V_M}{M_B S}\right)^2"
        r"\left(\dfrac{\Delta E_s}{\Delta E_t}\right)^2$"
        r"  (Weppner–Huggins, valid for $\tau \ll L^2/D$)",
    'Chiều dài khuếch tán': 'Diffusion length',
    'Cách lấy ΔEt': 'ΔEt method',
    'Q tích luỹ (mAh/g)': 'Cumulative Q (mAh/g)',
    'Q tích luỹ (mAh)': 'Cumulative Q (mAh)',
    'Ngưỡng phát hiện xung (% |I|max)': 'Pulse detection threshold (% of |I|max)',
    'S (cm²) – diện tích tiếp xúc': 'S (cm²) – electrode/electrolyte contact area',
    'L hiệu dụng': 'Effective L',
    'Tuỳ chọn nâng cao': 'Advanced options',
    'Khoảng thời gian fit √t (phần của τ)': '√t fit window (fraction of τ)',
    'Điểm lấy E1 (thứ tự điểm trong xung)': 'E1 point (index within the pulse)',
    'Bỏ xung ngắn hơn (s)': 'Ignore pulses shorter than (s)',
    'Không tìm thấy cặp xung–nghỉ nào. Kiểm tra ngưỡng phát hiện xung và dấu dòng.':
        'No pulse–rest pairs found. Check the pulse detection threshold and the current sign.',
    'Kết quả D': 'D results',
    'Toàn bộ phép đo & một xung': 'Whole measurement & single pulse',
    'Quasi-OCV, IR, quá thế': 'Quasi-OCV, IR, overpotential',
    'So sánh với dQ/dV': 'Compare with dQ/dV',
    'Hướng': 'Direction',
    'Chọn xung để phóng to': 'Pulse to zoom in on',
    't bắt đầu (s)': 't start (s)',
    'Bán kính hạt (hoặc độ dày màng/điện cực tuỳ mô hình).':
        'Particle radius (or film/electrode thickness, depending on the model).',
    'E1 = điện thế ngay sau khi bật dòng (sau bước IR).':
        'E1 = potential right after the current is switched on (after the IR step).',
    'Sạc (I>0)': 'Charge (I>0)',
    'Xả (I<0)': 'Discharge (I<0)',
    'Thêm một bộ dữ liệu GCD để so sánh vị trí đỉnh dQ/dV với cực tiểu của D (chuyển pha).':
        'Add a GCD dataset to compare dQ/dV peak positions with the minima of D (phase transitions).',
    'Bộ dữ liệu GCD': 'GCD dataset',
    'Cực tiểu của D thường trùng với đỉnh dQ/dV (vùng hai pha / chuyển pha), nơi giả thiết dung dịch rắn của GITT '
    'kém chính xác nhất.':
        'Minima of D usually coincide with dQ/dV peaks (two-phase regions / phase transitions), where the '
        'solid-solution assumption of GITT is least accurate.',
    'Nhập L trực tiếp': 'Enter L directly',
    'Tính từ m, V_M, M, S': 'From m, V_M, M, S',
    'Điện thế cân bằng E3': 'Equilibrium potential E3',
    'Dung lượng': 'Capacity',

    # ---------------- home ----------------
    'Quy trình làm việc': 'Workflow',
    'Các phân tích liên kết': 'Linked analyses',
    'Workspace hiện tại': 'Current workspace',
    '**Muốn thử ngay?** Nạp bộ dữ liệu mẫu (mô phỏng có thông số biết trước):':
        '**Want to try it right away?** Load the demo datasets (simulated with known parameters):',
    'Workspace đang trống.': 'The workspace is empty.',
    'Mẹo': 'Tips',
    'Số bộ': 'Datasets',

    # ---------------- LSV ----------------
    'Hướng quét': 'Sweep direction',
    'Ngưỡng mật độ dòng (mA/cm²)': 'Current density threshold (mA/cm²)',
    'Trục y log |j|': 'Log |j| y axis',
    'E cân bằng / E_corr (V)': 'E_eq / E_corr (V)',
    'Vùng Tafel anot (V)': 'Anodic Tafel region (V)',
    'Vùng Tafel catot (V)': 'Cathodic Tafel region (V)',
    'E cân bằng (V)': 'E_eq (V)',
    'R_u (Ω) – điện trở không bù': 'R_u (Ω) – uncompensated resistance',
    'Fit cả R_u': 'Also fit R_u',
    'Ràng buộc αa + αc = 1': 'Constrain αa + αc = 1',
    'Khoảng E dùng để fit': 'E range for fitting',
    'Phân tích Tafel': 'Tafel analysis',
    'Vùng nền (baseline) (V)': 'Baseline region (V)',
    'Vùng dòng tăng mạnh (V)': 'Current-rise region (V)',
    'Ngưỡng hay dùng: 0.01–0.1 mA/cm². Nên báo cáo kèm tốc độ quét và điện cực làm việc.':
        'Common thresholds: 0.01–0.1 mA/cm². Report them together with the scan rate and working electrode.',
    'α = 2.303RT/(nF·b). Vùng Tafel nên cách E cân bằng > ~50–60 mV và không bị giới hạn khuếch tán.':
        'α = 2.303RT/(nF·b). The Tafel region should be > ~50–60 mV away from E_eq and free of diffusion '
        'limitation.',
    'E onset tiếp tuyến (V)': 'Tangent E onset (V)',
    'Độ dốc Tafel (mV/dec)': 'Tafel slope (mV/dec)',
    'Anot (oxy hoá)': 'Anodic (oxidation)',
    'Catot (khử)': 'Cathodic (reduction)',
    'Tiếp tuyến nền': 'Baseline tangent',
    'Tiếp tuyến dốc': 'Rise tangent',

    # ---------------- t+ ----------------
    '(nhập tay)': '(manual entry)',
    '① Điện trở từ EIS trước / sau phân cực': '① Resistances from EIS before / after polarization',
    'EIS trước phân cực': 'EIS before polarization',
    'EIS sau phân cực (trạng thái ổn định)': 'EIS after polarization (steady state)',
    'Mạch fit': 'Fit circuit',
    'Các R tạo thành R_bề mặt': 'R elements forming R_interface',
    '② Dòng phân cực I₀ và I_ss': '② Polarization currents I₀ and I_ss',
    'Đường dòng–thời gian (CA)': 'Current–time curve (CA)',
    'Cách lấy I₀': 'I₀ method',
    'Cách lấy I_ss': 'I_ss method',
    '③ Kết quả': '③ Results',
    'trước': 'before',
    'sau': 'after',
    'EIS trước': 'EIS before',
    'EIS sau': 'EIS after',
    'Fit trước': 'Fit before',
    'Fit sau': 'Fit after',
    'R_b – điện trở khối (Ω)': 'R_b – bulk resistance (Ω)',
    'R₀ – điện trở bề mặt ban đầu (Ω)': 'R₀ – initial interfacial resistance (Ω)',
    'R_ss – điện trở bề mặt sau phân cực (Ω)': 'R_ss – interfacial resistance after polarization (Ω)',
    'Giá trị tự động lấy từ fit; có thể sửa tay. R_bề mặt là tổng điện trở của cả **hai** bề mặt.':
        'Values are taken from the fit automatically and can be edited. R_interface is the total resistance of '
        '**both** interfaces.',
    'Chọn phổ EIS trước/sau (hoặc nhập tay R ở bên phải).':
        'Select the EIS spectra before/after (or enter R manually on the right).',
    'Đoạn cuối dùng để lấy trung bình (%)': 'Tail fraction used for averaging (%)',
    'Iss (fit hàm mũ)': 'Iss (exponential fit)',
    'Iss (trung bình đuôi)': 'Iss (tail average)',
    "Không có đường CA – nhập I₀ và I_ss bằng tay (chọn 'Nhập tay').":
        "No CA curve – enter I₀ and I_ss manually (choose 'Manual').",
    'I0 (cực đại)': 'I0 (maximum)',
    'I0 (điểm đầu)': 'I0 (first point)',
    'I0 (ngoại suy t=0)': 'I0 (extrapolated to t=0)',
    'Cực đại đầu đường CA': 'Initial maximum of the CA curve',
    'Ngoại suy fit hàm mũ t=0': 'Exponential fit extrapolated to t=0',
    'Điểm đầu tiên': 'First point',
    'Nhập tay': 'Manual',
    'Tiệm cận fit hàm mũ': 'Asymptote of exponential fit',
    'Trung bình đoạn cuối': 'Tail average',
    'Đại lượng': 'Quantity',
    'I0 điểm đầu': 'I0 first point',
    'I0 cực đại': 'I0 maximum',
    'I0 ngoại suy': 'I0 extrapolated',
    'Iss trung bình đuôi': 'Iss tail average',
    'Fit hàm mũ': 'Exponential fit',
    'EIS Li|Li trước phân cực': 'EIS Li|Li before polarization',
    'EIS Li|Li sau phân cực': 'EIS Li|Li after polarization',

    # ---------------- echem/io ----------------
    'Phổ tổng trở (EIS)': 'Impedance spectroscopy (EIS)',
    'Sạc-xả dòng không đổi (GCD)': 'Galvanostatic charge–discharge (GCD)',
    'Dòng theo thời gian (CA) – dùng cho t+': 'Chronoamperometry (CA) – for t+',
    'Xung dòng HPPC': 'HPPC current pulses',
    'mAh/g (đã chuẩn hoá)': 'mAh/g (normalized)',
    'Tần số': 'Frequency',
    "Z' (phần thực)": "Z' (real part)",
    "Z'' (phần ảo)": "Z'' (imaginary part)",
    'Điện thế E': 'Potential E',
    'Dòng I': 'Current I',
    'Thời gian': 'Time',
    'Điện áp': 'Voltage',
    'Bước (step)': 'Step',
    'File rỗng.': 'Empty file.',
    'Không tìm thấy bảng số liệu trong file.': 'No data table found in the file.',
    'Không tìm thấy vùng số liệu trong sheet.': 'No numeric data found in the sheet.',
    'Dấu phẩy': 'comma',
    'Chấm phẩy': 'semicolon',
    'Khoảng trắng': 'whitespace',

    # ---------------- echem/eis ----------------
    'Bán cung đơn (dung dịch + chuyển điện tích)': 'Single arc (electrolyte + charge transfer)',
    'Randles với Warburg bán vô hạn': 'Randles with semi-infinite Warburg',
    'Randles đầy đủ (Warburg nối tiếp R_ct)': 'Full Randles (Warburg in series with R_ct)',
    'Hai bán cung (SEI/CEI + chuyển điện tích)': 'Two arcs (SEI/CEI + charge transfer)',
    'Hai bán cung + Warburg': 'Two arcs + Warburg',
    'Hai bán cung + CPE khuếch tán': 'Two arcs + diffusion CPE',
    'Cảm kháng + hai bán cung + Warburg hữu hạn': 'Inductance + two arcs + finite Warburg',
    'Bán cung + Warburg hữu hạn (transmissive)': 'Arc + finite Warburg (transmissive)',
    'Điện cực chặn (blocking) – độ dẫn ion': 'Blocking electrodes – ionic conductivity',
    'Điện giải rắn: khối + biên hạt/điện cực chặn': 'Solid electrolyte: bulk + grain boundary/blocking electrode',
    'Tất cả tham số đều bị cố định.': 'All parameters are fixed.',
    'Fit thất bại.': 'Fit failed.',
    "Biểu thức mạch bị rỗng ở một vị trí (kiểm tra dấu '-' hoặc ',').":
        "The circuit string has an empty element (check the '-' and ',' signs).",
    'Số dấu ngoặc mở/đóng không khớp.': 'Unbalanced parentheses.',
    'f đặc trưng (Hz)': 'Characteristic f (Hz)',
    'p(...) cần ít nhất hai nhánh, ví dụ p(R1,CPE1).': 'p(...) needs at least two branches, e.g. p(R1,CPE1).',

    # ---------------- other echem modules ----------------
    'Các đường CV không có vùng điện thế chung.': 'The CV curves have no common potential range.',
    'Tỉ lệ (%)': 'Share (%)',
    'Vùng Tafel có quá ít điểm.': 'Too few points in the Tafel region.',
    # ---------------- Hecaion update: icon buttons, LSV/Tafel split, Bruce–Vincent t+ ----------------
    'Tải bảng kết quả (CSV)': 'Download the result table (CSV)',
    'Nạp dữ liệu mẫu': 'Load sample data',
    'Dữ liệu chỉ nằm trong bộ nhớ của phiên làm việc này: không ghi lên server, người khác không xem được, và sẽ '
    'mất khi đóng hoặc tải lại trang. Hãy tải kết quả (CSV, ảnh) hoặc cả workspace (.zip) về máy; lần sau mở lại '
    'bằng nút Mở.':
        'Your data live only in the memory of this session: nothing is written to the server, nobody else can see '
        'them, and they are lost when you close or reload the page. Download your results (CSV, images) or the '
        'whole workspace (.zip); next time, reopen it with the Open button.',
    'Tải workspace về máy (.zip)': 'Download the workspace (.zip)',
    'Lưu': 'Save',
    'Chuyển sang giao diện tối': 'Switch to dark mode',
    'Chuyển sang giao diện sáng': 'Switch to light mode',
    'Mở': 'Open',
    'Mở workspace đã lưu (.zip)': 'Open a saved workspace (.zip)',
    'Kiểu đồ thị': 'Plot style',
    'Xuất ảnh': 'Image export',
    'Lưu thay đổi': 'Save changes',
    'Lưu tên, nhãn và thông số đã sửa trong bảng.': 'Save the names, labels and parameters edited in the table.',
    'Xoá mục đã chọn': 'Delete selected',
    'Xoá các hàng đã đánh dấu ở cột Chọn.': 'Delete the rows ticked in the Select column.',
    'Xoá tất cả': 'Delete all',
    'Thêm dữ liệu mẫu': 'Add sample data',
    'File đo mẫu (.zip)': 'Sample files (.zip)',
    'Các file giống file xuất từ máy đo, để thử bước nhập dữ liệu.':
        'Files that look like instrument exports, to try the import step.',
    'Dữ liệu chuẩn hoá (CSV)': 'Standardized data (CSV)',
    'Tải dữ liệu đã chuẩn hoá đơn vị (CSV)': 'Download the data in standardized units (CSV)',
    'Gợi ý λ': 'Suggest λ',
    'Fit tất cả': 'Fit all',
    'Ma trận DRT': 'DRT matrix',
    'Tải đường DRT (CSV)': 'Download the DRT curve (CSV)',
    'Tải bảng đỉnh DRT (CSV)': 'Download the DRT peak table (CSV)',
    'Tải ma trận DRT (CSV)': 'Download the DRT matrix (CSV)',
    'Các đường (CSV)': 'Curves (CSV)',
    'Ma trận dQ/dV (CSV)': 'dQ/dV matrix (CSV)',
    'Nạp toàn bộ dữ liệu mẫu': 'Load all sample data',
    'Quét thế tuyến tính (LSV / Tafel)': 'Linear sweep voltammetry (LSV / Tafel)',
    'LSV – cửa sổ ổn định điện hoá (ESW)': 'LSV – electrochemical stability window (ESW)',
    'Quét thế tuyến tính để tìm giới hạn ổn định oxy hoá / khử của điện giải. Phân tích động học (Tafel, '
    'Butler–Volmer) nằm ở trang **Tafel**.':
        'Linear sweep to find the oxidative / reductive stability limits of the electrolyte. Kinetic analysis '
        '(Tafel, Butler–Volmer) is on the **Tafel** page.',
    'Tafel – động học điện cực (i₀, α)': 'Tafel – electrode kinetics (i₀, α)',
    'Dùng đường phân cực đo chậm (LSV / Tafel) quanh thế cân bằng. Dữ liệu thuộc loại **LSV** trong workspace.':
        'Use a slowly recorded polarization curve (LSV / Tafel) around the equilibrium potential. The data are of '
        'the **LSV** type in the workspace.',
    'Với tế bào đối xứng Li|Li, đường phân cực chậm cho i₀ và α của phản ứng Li⁺/Li tại bề mặt điện cực.':
        'For a symmetric Li|Li cell, a slow polarization curve gives i₀ and α of the Li⁺/Li reaction at the '
        'electrode surface.',
    'Số vận chuyển cation t⁺ – phương pháp Bruce–Vincent': 'Cation transference number t⁺ – Bruce–Vincent method',
    'Tế bào đối xứng (vd. Li | điện giải | Li) được phân cực một hiệu thế nhỏ ΔV (thường 10 mV). Dòng giảm từ giá '
    'trị ban đầu I₀ về dòng ổn định I_ss, khi chỉ còn cation mang dòng. EIS đo trước và sau phân cực cho điện trở '
    'bề mặt R₀ và R_ss.':
        'A symmetric cell (e.g. Li | electrolyte | Li) is polarized by a small voltage ΔV (typically 10 mV). The '
        'current decays from its initial value I₀ to the steady-state current I_ss, when only the cation carries '
        'current. EIS before and after the polarization gives the interfacial resistances R₀ and R_ss.',
    'Công thức và điều kiện áp dụng': 'Formula and conditions of validity',
    '**Bruce–Vincent** (có hiệu chỉnh lớp thụ động trên bề mặt điện cực):':
        '**Bruce–Vincent** (with correction for the passivation layers on the electrodes):',
    '- **ΔV**: hiệu thế phân cực\n- **I₀**, **I_ss**: dòng ban đầu và dòng ổn định\n- **R₀**, **R_ss**: điện trở '
    'bề mặt trước và sau phân cực (tổng của **cả hai** bề mặt)':
        '- **ΔV**: polarization voltage\n- **I₀**, **I_ss**: initial and steady-state current\n- **R₀**, **R_ss**: '
        'interfacial resistance before and after polarization (sum of **both** interfaces)',
    '**Điều kiện áp dụng**\n- ΔV nhỏ, để dòng tỉ lệ tuyến tính với quá thế bề mặt.\n- Điện giải loãng, gần lý '
    'tưởng; dòng I_ss đã thật sự ổn định.\n- I₀ nên tính từ EIS: I₀ = ΔV/(R_b + R₀), vì dòng đo ở t → 0 bị lẫn dòng '
    'nạp lớp kép.\n- Nếu bỏ qua bề mặt (R₀ = R_ss = 0), công thức trở về tỉ số của Evans: t⁺ = I_ss/I₀.':
        '**Conditions of validity**\n- Small ΔV, so that the current is linear in the interfacial overpotential.\n'
        '- Dilute, near-ideal electrolyte; I_ss has truly reached steady state.\n- I₀ is best calculated from EIS: '
        'I₀ = ΔV/(R_b + R₀), because the current measured at t → 0 includes double-layer charging.\n- Ignoring '
        'the interfaces (R₀ = R_ss = 0), the formula reduces to the Evans ratio: t⁺ = I_ss/I₀.',
    'ΔV/(R_b + R₀) – tính từ EIS (khuyên dùng)': 'ΔV/(R_b + R₀) – from EIS (recommended)',
    'I_ss/I₀ (Evans, chưa hiệu chỉnh bề mặt)': 'I_ss/I₀ (Evans, no interfacial correction)',
    'Phần hiệu thế rơi trên bề mặt điện cực lúc đầu / lúc ổn định.':
        'Voltage drop across the electrode interfaces at the start / at steady state.',
    'R bề mặt thay đổi': 'Change in interfacial R',
    'ΔR bề mặt (%)': 'ΔR interface (%)',
    'ΔV phải lớn hơn I₀R₀ và I_ss·R_ss. Hãy kiểm tra lại R₀, R_ss (tổng của hai bề mặt, đơn vị Ω) và các dòng.':
        'ΔV must be larger than I₀R₀ and I_ss·R_ss. Check R₀, R_ss (the sum of both interfaces, in Ω) and the '
        'currents.',
    't⁺ nằm ngoài khoảng (0, 1). Hãy kiểm tra dòng ổn định (đã đủ thời gian phân cực chưa) và các điện trở R₀, '
    'R_ss.':
        't⁺ is outside (0, 1). Check that the current has reached steady state (long enough polarization) and '
        'the resistances R₀, R_ss.',
    # ---------------- web app (no storage), theory help, axis settings ----------------
    '**Dữ liệu của bạn chỉ nằm trong phiên làm việc này.** App không lưu file đo hay kết quả lên server, người dùng '
    'khác không xem được, và mọi thứ sẽ mất khi đóng hoặc tải lại trang. Hãy tải kết quả về máy trước khi rời đi.':
        '**Your data stay only in this session.** The app does not store your files or results on the server, '
        'other users cannot see them, and everything is lost when you close or reload the page. Download your '
        'results before you leave.',
    ':material/lock: File tải lên chỉ dùng trong phiên làm việc này và không được lưu lên server. Tải kết quả hoặc '
    'workspace (.zip) về máy trước khi đóng trang.':
        ':material/lock: Uploaded files are used only in this session and are not stored on the server. Download '
        'your results or the workspace (.zip) before closing the page.',
    'Lý thuyết': 'Theory',
    'Lý thuyết của phép đo': 'Theory behind the measurement',
    'Tham khảo': 'References',
    'Trục': 'Axes',
    'Chỉnh trục: khoảng hiển thị, bước vạch chia, thang tuyến tính / log, định dạng số':
        'Axis settings: range, tick step, linear / log scale, number format',
    'Thang đo': 'Scale',
    'Mặc định': 'Default',
    'Tuyến tính': 'Linear',
    'Mặc định: như đồ thị gốc. Log: các giá trị ≤ 0 không hiển thị.':
        'Default: as in the original plot. Log: values ≤ 0 are not shown.',
    'Khoảng tự động': 'Automatic range',
    ':material/warning: Thang log cần min và max > 0.': ':material/warning: A log scale needs min and max > 0.',
    ':material/warning: Min và max phải khác nhau.': ':material/warning: Min and max must differ.',
    'Đồ thị giữ tỉ lệ 1:1 giữa hai trục (Nyquist): khung trục giữ đúng kích thước, khoảng của một trục được nới '
    'ra để giữ tỉ lệ.':
        'This plot keeps a 1:1 ratio between its axes (Nyquist): the frame keeps its size and the range of one '
        'axis is widened to keep the ratio.',
    'Vạch chia chính': 'Major ticks',
    'Tự động': 'Automatic',
    'Mỗi decade': 'Every decade',
    'Vạch phụ (2 … 9)': 'Minor ticks (2 … 9)',
    'Bước vạch chia (0 = tự động)': 'Tick step (0 = automatic)',
    'Khoảng cách giữa hai vạch chia chính, theo đơn vị của trục. Ví dụ 0.5 → 0, 0.5, 1.0 …':
        'Distance between two major ticks, in axis units. E.g. 0.5 → 0, 0.5, 1.0 …',
    'Vạch phụ (số khoảng giữa hai vạch chính)': 'Minor ticks (intervals between two major ticks)',
    'Định dạng số': 'Number format',
    'Thập phân (0.25)': 'Decimal (0.25)',
    'Khoa học (2.5e-1)': 'Scientific (2.5e-1)',
    'Lũy thừa (10ⁿ)': 'Power (10ⁿ)',
    'Số lẻ': 'Decimals',
    'Số chữ số sau dấu thập phân': 'Digits after the decimal point',
    'Đặt lại tất cả trục': 'Reset all axes',
    # ---------------- series look, plot size, vector export ----------------
    'Hướng ra ngoài': 'Outward',
    'Hướng vào trong': 'Inward',
    'File vector để sửa trong Adobe Illustrator (SVG, EPS, PDF) hoặc số liệu cho Origin (CSV): dùng nút **Xuất** '
    'phía trên mỗi đồ thị.':
        'Vector files to edit in Adobe Illustrator (SVG, EPS, PDF) or data for Origin (CSV): use the **Export** '
        'button above each plot.',
    'Chuỗi': 'Series',
    'Màu đường và màu điểm (chọn riêng từng chuỗi), độ dày đường, cỡ điểm':
        'Line and marker colours (set separately for each series), line width, marker size',
    'Đường': 'Line',
    'Điểm': 'Marker',
    'Đường + điểm': 'Line + marker',
    'Màu đường': 'Line colour',
    'Màu điểm': 'Marker colour',
    'Áp dụng cho': 'Apply to',
    'Tất cả chuỗi': 'All series',
    'Độ dày đường (px)': 'Line width (px)',
    'Cỡ điểm (px)': 'Marker size (px)',
    'Đặt lại màu và nét': 'Reset colours and lines',
    'Xuất': 'Export',
    'Lưu đồ thị dạng vector (SVG, EPS, PDF) để chỉnh trong Adobe Illustrator, hoặc số liệu (CSV) để vẽ lại trong '
    'Origin':
        'Save the plot as a vector file (SVG, EPS, PDF) to edit in Adobe Illustrator, or its data (CSV) to re-plot '
        'in Origin',
    'Kích thước tự động': 'Automatic size',
    'Định dạng file': 'File format',
    'Tạo file': 'Create file',
    'Đang tạo file…': 'Creating the file…',
    # removing single plot elements, axes frame size (ui/common.py)
    'dưới': 'bottom',
    'trên': 'top',
    'trái': 'left',
    'phải': 'right',
    'Cạnh khung': 'Frame edge',
    'Số trên trục': 'Tick label',
    'Tên trục': 'Axis title',
    'Mục chú thích': 'Legend entry',
    'Tiêu đề chú thích': 'Legend title',
    'Ghi chú': 'Note',
    'Hình vẽ': 'Shape',
    'Tiêu đề đồ thị': 'Plot title',
    'Xoá chi tiết': 'Remove details',
    'Chuỗi số liệu': 'Data series',
    'Điểm số liệu': 'Data point',
    'Nhãn điểm': 'Point label',
    'Tất cả nhãn điểm': 'All point labels',
    'Thanh sai số': 'Error bars',
    'Thanh màu': 'Colour bar',
    'Tên thanh màu': 'Colour bar title',
    'Số trên thanh màu': 'Colour bar number',
    'Tất cả số trên thanh màu': 'All colour bar numbers',
    'Lưới': 'Grid',
    'Tất cả vạch chia': 'All tick marks',
    'Tất cả số trên trục': 'All axis numbers',
    'Toàn bộ chú thích': 'Whole legend',
    # names of the samples in the plots (workspace table)
    'Tên trên đồ thị': 'Name in the plots',
    'Tên mẫu hiện trong chú thích của mọi đồ thị, độc lập với tên file. Để trống = dùng cột Tên.':
        'Sample name shown in the legend of every plot, independent of the file name. Empty = the Name column.',
    'Khung trục': 'Axes frame',
    'Bấm để xoá': 'Click to remove',
    'Chế độ xoá: bấm vào thành phần cần xoá': 'Remove mode: click the element to remove',
    'Khôi phục tất cả': 'Restore all',
    'Khôi phục các thành phần đã xoá': 'Restore removed elements',
    'Khôi phục': 'Restore',
    'Khung trục (px)': 'Axes frame (px)',
    'Rộng': 'Width',
    'tự động': 'auto',
    'Đang lấy đồ thị trên màn hình…': 'Reading the plot on screen…',
    'SVG, EPS, PDF là hình vector: chữ, đường và điểm vẫn chỉnh được trong Adobe Illustrator (Origin chỉ chèn '
    'chúng như một hình ảnh). PNG là ảnh 300 dpi. CSV chứa số liệu của từng đường để vẽ lại trong Origin.':
        'SVG, EPS and PDF are vector files: text, lines and points stay editable in Adobe Illustrator (Origin only '
        'inserts them as a picture). PNG is a 300 dpi image. CSV holds the data of every curve for replotting in '
        'Origin.',
}

EN_TEMPLATES = {
    'Chưa có dữ liệu loại **{}** trong workspace. Hãy vào trang **Nhập & quản lý dữ liệu** để tải file đo, hoặc '
    'nạp bộ dữ liệu mẫu để thử.':
        'No **{}** data in the workspace yet. Go to **Import & manage data** to upload measurement files, or load '
        'the demo data to try the app.',
    'Workspace: **{}** bộ dữ liệu': 'Workspace: **{}** datasets',
    'Không đọc được workspace: {}': 'Could not read the workspace: {}',
    'File đầu: **{}** — {} dòng, {} cột; phân cách: {}': 'First file: **{}** — {} rows, {} columns; delimiter: {}',
    '; {} khối dữ liệu (cột `_block`)': '; {} data blocks (column `_block`)',
    'Chưa chuẩn hoá được: {}': 'Could not standardize the data yet: {}',
    'χ² (đã chia bậc tự do) = {} · {}': 'χ² (reduced) = {} · {}',
    'Fit lỗi: {}': 'Fit error: {}',
    'Phát hiện **{}** chu kỳ, {} bước sạc, {} bước xả, {} bước nghỉ.':
        'Detected **{}** cycles, {} charge steps, {} discharge steps, {} rest steps.',
    'Dung lượng ({})': 'Capacity ({})',
    'Phát hiện {} xung ({} sạc, {} xả). τ trung bình = {} s.':
        'Detected {} pulses ({} charge, {} discharge). Mean τ = {} s.',
    '{} xung có L²/(Dτ) < 5 → điều kiện τ ≪ L²/D có thể không thoả, D kém tin cậy.':
        '{} pulse(s) with L²/(Dτ) < 5 → the condition τ ≪ L²/D may not hold; D is less reliable there.',
    'Không tính được: {}': 'Could not compute: {}',
    "Chưa chọn cột cho '{}'.": "No column selected for '{}'.",
    "Phần tử không hợp lệ: '{}'. Dùng R, C, L, CPE, W, Wo, Ws kèm chỉ số (vd. R1).":
        "Invalid element: '{}'. Use R, C, L, CPE, W, Wo, Ws with an index (e.g. R1).",
    "Tên phần tử bị trùng: '{}'.": "Duplicate element name: '{}'.",
    'Không tách được nhánh {} cho v = {}': 'Could not separate the {} branch for v = {}',
    # runtime strings built by concatenation or with Vietnamese abbreviations (CK = chu kỳ = cycle)
    'Đã thêm: {}': 'Added: {}',
    'CK {}': 'Cycle {}',
    '{} – CK {}': '{} – cycle {}',
    '|dQ/dV| CK {}': '|dQ/dV| cycle {}',
    'Q_CK{}_{}': 'Q_cyc{}_{}',
    'V_CK{}_{}': 'V_cyc{}_{}',
    'dQdV_CK{}_{}': 'dQdV_cyc{}_{}',
    'CK{}': 'cyc{}',
    'Thêm {} file vào workspace': 'Add {} file(s) to the workspace',
    'ΔV = {} mV khá lớn. Phương pháp Bruce–Vincent giả thiết ΔV nhỏ (thường 10 mV) để dòng tỉ lệ tuyến tính với '
    'quá thế bề mặt; ΔV lớn thường làm t⁺ sai lệch.':
        'ΔV = {} mV is rather large. The Bruce–Vincent method assumes a small ΔV (typically 10 mV) so that the '
        'current is linear in the interfacial overpotential; a large ΔV usually biases t⁺.',
    'I₀ đo trực tiếp có thể bị lẫn dòng nạp lớp kép và phụ thuộc tốc độ lấy mẫu của máy đo. Để so sánh: I₀ = '
    'ΔV/(R_b + R₀) = {} µA.':
        "A directly measured I₀ can include double-layer charging and depends on the instrument's sampling rate. "
        'For comparison: I₀ = ΔV/(R_b + R₀) = {} µA.',
    't⁺ trung bình (n = {})': 'Mean t⁺ (n = {})',
    'Chỉ hiện {} chuỗi đầu tiên.': 'Only the first {} series are listed.',
    'Tải {}': 'Download {}',
    'Không tạo được file: {}': 'Could not create the file: {}',
    'Đã xoá ({})': 'Removed ({})',
    'Khung trục: {} × {} cm, chữ {} pt. File xuất có đúng khung trục này.':
        'Axes frame: {} × {} cm, text {} pt. The exported file has exactly this frame.',
    'Ô trống = theo đồ thị trên màn hình. Chữ {} pt. Kéo cạnh phải, cạnh dưới hoặc góc của khung trục để đổi kích '
    'thước (nhấp đúp vào cạnh để trả về tự động).':
        'Empty = as the plot on screen. Text {} pt. Drag the right edge, bottom edge or corner of the axes frame to '
        'resize it (double-click an edge to return to the automatic size).',
}
