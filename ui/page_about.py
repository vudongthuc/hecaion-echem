"""About: a few words from the developer of Hecaion. No e-mail address or phone number: the site is public."""
from ui.i18n import L, st

from ui import layout
from ui.layout import esc

FACEBOOK = "https://www.facebook.com/nhim.xitrum.3"


def render():
    with st.container(key="ele_hero"):
        layout.eyebrow(L("Giới thiệu", "About"))
        st.html(f'<h1 class="ele-display">{esc(L("Về tôi", "About me"))}</h1><p class="ele-lead">' + esc(L(
            "Tôi là Vu Dong Thuc, đang làm nghiên cứu viên sau tiến sĩ tại Viện Vật lý Hoá học Đại Liên, Viện Hàn lâm "
            "Khoa học Trung Quốc. Tôi nghiên cứu về pin lithium. Hecaion là công cụ tôi xây dựng để xử lý số liệu điện "
            "hoá, từ dữ liệu thô đến hình.",
            "I am Vu Dong Thuc, a postdoctoral researcher at the Dalian Institute of Chemical Physics, Chinese Academy "
            "of Sciences. My research is on Li batteries. Hecaion is the tool I built to process electrochemical data, "
            "from raw data to figures.")) + "</p>")
        st.link_button("Facebook", FACEBOOK, icon=":material/open_in_new:")
