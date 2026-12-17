from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class DesktopUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / 'index.html').read_text(encoding='utf-8')

    def test_lan_panel_has_all_ipv4_controls_referenced_by_script(self):
        for element_id in (
            'folioLanIpRow', 'folioLanIp', 'folioLanPort', 'folioCopyLanIp',
            'folioLanLinkRow', 'folioLanLink', 'folioCopyLan',
            'folioLanAlternatives', 'folioCopyLocal',
        ):
            with self.subTest(element_id=element_id):
                self.assertIn(f'id="{element_id}"', self.html)

    def test_animation_optimization_control_is_removed(self):
        self.assertNotIn('motion-opt', self.html)
        self.assertNotIn('motion-setting', self.html)
        self.assertNotIn('Оптимизировать анимации', self.html)

    def test_realistic_page_flip_is_available_and_local(self):
        h=(Path(__file__).resolve().parents[1]/'index.html').read_text(encoding='utf-8')
        self.assertIn('value="pageflip"',h)
        self.assertNotIn('cdn.',h)

    def test_page_flip_supports_reverse_and_disables_hover_corner_fold(self):
        h=(Path(__file__).resolve().parents[1]/'index.html').read_text(encoding='utf-8')
        self.assertIn('function flip3d(d)',h)
        self.assertIn("fwd?-180:180",h)

    def test_audio_word_is_glowing_without_filled_highlight(self):
        self.assertIn('::highlight(hw){background-color:transparent', self.html)
        self.assertIn('text-shadow:0 0 1px var(--voice-mark', self.html)
        self.assertIn('flipRangesForOffsets(cs,ce)', self.html)
        self.assertIn('Цвет свечения:', self.html)

    def test_audio_player_has_glass_surface_without_replacing_audio_controls(self):
        h=(Path(__file__).resolve().parents[1]/'index.html').read_text(encoding='utf-8')
        self.assertIn('#ap>.cb',h)
        self.assertIn('id=apl',h)

    def test_settings_dock_is_offset_from_native_window_close_button(self):
        self.assertIn('@media(min-width:700px){#folioDock{right:66px;top:12px}', self.html)
        self.assertIn('max-height:min(82dvh,860px);overflow-y:auto', self.html)

    def test_app_settings_include_page_turning_and_sync_with_reader_control(self):
        for marker in ('folioFlipSelect', 'folioOpenFlipSettings', 'setFolioFlipMode', 'readerFlip.value=mode'):
            self.assertIn(marker, self.html)

    def test_custom_background_supports_image_gif_video_and_brightness(self):
        for marker in ('folioBackgroundFile', 'image/gif', 'video/mp4', 'folioBackgroundBrightness', 'applyFolioBackground'):
            self.assertIn(marker, self.html)
        self.assertIn('background:color-mix(in srgb,var(--bg) 27%,transparent)!important', self.html)

    def test_progress_indicator_has_no_extra_refractive_bubble(self):
        self.assertNotIn('<i class=pl></i>', self.html)
        self.assertIn('pb .pl{display:none!important}', self.html)

    def test_server_build_marker_is_visible(self):
        self.assertIn("const FOLIO_BUILD='1.4.7'", self.html)
        self.assertIn('folioVersionStatus', self.html)

    def test_phone_panel_compares_server_to_the_current_release(self):
        self.assertIn("actual==='1.4.7'", self.html)
        self.assertIn("actual!=='1.4.7'", self.html)
        self.assertNotIn("actual==='1.4.5'", self.html)

    def test_english_interface_selector_and_language_dictionary_are_present(self):
        self.assertIn('id="folioLanguage"', self.html)
        self.assertIn('<option value="en">English</option>', self.html)
        self.assertIn("'Внешний вид':'Appearance'", self.html)
        self.assertIn("'Глава':'Chapter'", self.html)

    def test_sync_player_hides_down_then_shows_timed_white_handle(self):
        self.assertIn("player.classList.add('closing')", self.html)
        self.assertIn("player.classList.remove('on','closing')", self.html)
        self.assertIn("rpIndicatorTimer=setTimeout", self.html)
        self.assertIn("},6000)", self.html)
        self.assertIn('#rpHandle i{display:block;width:52px;height:4px', self.html)
        self.assertIn('function scheduleRpHandle()', self.html)
        self.assertIn("if(!player.classList.contains('on')){finish();return}", self.html)

    def test_reader_sync_player_is_capsule_with_progress_ring_and_speed(self):
        for marker in ('class=rp-play', 'rp-ring-fg', 'id=rspd', 'id=rseek', 'id=rlock', 'id=rfl', 'data-vc="#78a9dc"', 'voice-custom-player'):
            self.assertIn(marker, self.html)
        self.assertIn('#rd #rp .rp-play', self.html)
        self.assertIn('flex:none;margin:0 2px', self.html)

    def test_player_uses_svg_icons_instead_of_emoji(self):
        for glyph in ('\u23ee', '\u23ed', '\U0001f319', '\u2304'):
            self.assertNotIn(glyph, self.html)
        self.assertIn('const IC={', self.html)
        self.assertIn('function setIcon(', self.html)

    def test_translation_is_incremental_and_ignores_reader_noise(self):
        self.assertIn('function translateUi(targets)', self.html)
        self.assertIn('FOLIO_TR_NOISE', self.html)
        self.assertIn('#voiceGlowLayer', self.html)

    def test_heavy_paths_are_cached(self):
        h=(Path(__file__).resolve().parents[1]/'index.html').read_text(encoding='utf-8')
        self.assertIn('colCache',h)
        self.assertIn('offCache',h)

    def test_sync_alignment_uses_stem_normalisation(self):
        self.assertIn('function syNorm(', self.html)
        self.assertIn('nw.push(syNorm(m[0]))', self.html)

    def test_sync_page_turn_is_instant_with_lookahead_and_glow_is_clipped(self):
        for marker in ('function syTurn(', 'mappedWordAt(g+.45)', 'function glowRefresh(', 'performance.now()-SYturnAt>900', 'r.right<=vb.left+1'):
            self.assertIn(marker, self.html)

    def test_glow_mode_word_or_letters_is_selectable(self):
        for marker in ('id=rgm', "glowMode:'word'", 'html.gm-letters ::highlight(hw)', 'function applyGlowMode('):
            self.assertIn(marker, self.html)

    def test_text_search_shows_loading_in_sync_chip(self):
        for marker in ('async function jumpToAudioWordCore()', "SYfind?'Поиск…'", '.rp-sync-state.busy'):
            self.assertIn(marker, self.html)
        self.assertNotIn('Ищу привязку текущего места', self.html)

    def test_default_animation_is_blur_and_pageflip_has_no_page_limit(self):
        self.assertIn("an:'blur',md:'page'", self.html)
        self.assertNotIn('больше 1200 страниц', self.html)
        for marker in ('const FLIP_WIN=96', "queueFlipWindow('jump')", 'flip-ready', 'function flipHostEl('):
            self.assertIn(marker, self.html)

    def test_closing_sync_player_moves_menu_button_smoothly(self):
        self.assertIn("rd.classList.add('rp-leaving')", self.html)
        self.assertIn('bottom .46s cubic-bezier(.2,.8,.2,1)', self.html)

    def test_glow_fades_in_and_out_and_is_clipped_to_text_area(self):
        for marker in ('function hlSetRanges(', "'hwi1'", "'hwo2'", 'const VG_MS=150', 'svg.style.clipPath=clip', 'tok!==hlTok'):
            self.assertIn(marker, self.html)
        self.assertIn('::highlight(hwi1)', self.html)
        self.assertIn('html.gm-letters ::highlight(hwo1)', self.html)

    def test_pageflip_is_layered_and_not_selectable_while_flipping(self):
        h=(Path(__file__).resolve().parents[1]/'index.html').read_text(encoding='utf-8')
        self.assertIn('.lf-box{',h)
        self.assertIn('pointer-events:none',h)

    def test_resize_uses_veil_instead_of_visible_reflow(self):
        h=(Path(__file__).resolve().parents[1]/'index.html').read_text(encoding='utf-8')
        self.assertNotIn('relayout',h)
        self.assertNotIn('Подгоняю страницы…\',true',h)

    def test_book_opening_has_clean_loader(self):
        for marker in ("rd.className='on hid loading'", '#rd.loading{opacity:0', '#busy.bare .busy-card', 'function bdPause('):
            self.assertIn(marker, self.html)

    def test_custom_scrollbars_are_transparent_and_compact(self):
        self.assertIn('::-webkit-scrollbar-track{background:transparent', self.html)
        self.assertIn('width:5px;height:5px', self.html)
        self.assertIn('scrollbar-width:thin', self.html)


    def test_mobile_audio_glow_uses_css_pixel_viewbox(self):
        self.assertIn("svg.setAttribute('viewBox',`0 0 ${width} ${height}`)", self.html)
        self.assertIn("r.left-box.left-2", self.html)
        self.assertIn("visualViewport.addEventListener('resize'", self.html)
        self.assertIn("#voiceGlowLayer{position:fixed", self.html)

    def test_interface_translation_observer_does_not_loop(self):
        self.assertIn("if(folioTranslateObserver)folioTranslateObserver.disconnect()", self.html)
        self.assertIn("folioTranslateObserver.observe(document.body,{childList:true,subtree:true,characterData:true})", self.html)
        self.assertIn("'#rd #rp'", self.html)

    def test_player_lock_is_saved_and_reflected_accessibly(self):
        self.assertIn("const syncLocked=b.syncLock!==false", self.html)
        self.assertIn("b.syncLock=true", self.html)
        self.assertIn("b.setAttribute('aria-pressed',String(locked))", self.html)

    def test_home_screen_card_has_text_size_and_media_upload(self):
        for marker in ('folioHomeCardFile', 'image/png', 'image/gif', 'video/mp4', 'folioHomeCardText', 'folioHomeCardHeight'):
            self.assertIn(marker, self.html)
        self.assertIn('homeCardMarkup()', self.html)

    def test_mobile_exit_and_action_icons_are_present(self):
        self.assertIn('id="readerExitFixed"', self.html)
        self.assertIn('@media(max-width:700px){#readerExitFixed{display:flex}', self.html)
        self.assertIn('data-m=share title="Поделиться"', self.html)
        self.assertIn('data-m=pen title="Рисовать"', self.html)
        self.assertIn('data-m=mode title="Режим чтения"', self.html)
        self.assertIn('data-m=bm id=bmb title="Закладка"', self.html)

    def test_reader_quick_action_icons_use_apple_like_outline_style(self):
        self.assertIn('#mu .ir button svg{display:block;width:19px;height:19px', self.html)
        self.assertIn('fill:none!important;stroke:currentColor;stroke-width:1.65', self.html)
        self.assertIn('box-shadow:inset 0 1px 0 #ffffff66,0 2px 6px #0000000a', self.html)
        self.assertNotIn('#mu .ir button{flex:1;border:1px solid #ffffff30;background:var(--glass);backdrop-filter:blur(20px) saturate(180%);-webkit-backdrop-filter:blur(20px);color:var(--fg);border-radius:22px;height:50px;font-size:19px;cursor:pointer;box-shadow:0 8px 24px #0003}', self.html)

    def test_chapter_navigation_preserves_nested_epub_links_and_normalizes_numbers(self):
        self.assertIn('tocFragments=new Map()', self.html)
        self.assertIn("normalizeTocTitle(raw)", self.html)
        self.assertIn("'Глава '+String(Number(n[1]))", self.html)
        self.assertIn('data-toc-depth', self.html)

    def test_nav_gesture_cleans_up_pointer_capture_and_vertical_drift(self):
        self.assertIn("tb.onlostpointercapture=e=>finish(e,false)", self.html)
        self.assertIn("window.addEventListener('blur',()=>finish(null,false))", self.html)
        self.assertIn('keep sampling X while capture is active', self.html)

    def test_settings_panel_has_animated_open_and_close(self):
        self.assertIn('@keyframes folioPanelIn', self.html)
        self.assertIn('@keyframes folioPanelOut', self.html)
        self.assertIn('function closeFolioPanel()', self.html)

if __name__ == '__main__':
    unittest.main()
