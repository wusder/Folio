from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BuildPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = (ROOT / "build_installer.bat").read_text(encoding="utf-8-sig")
        cls.iss = (ROOT / "Folio-Setup.iss").read_text(encoding="utf-8-sig")

    def test_build_uses_unique_run_id_and_separate_directories(self):
        for marker in ("BUILD_ID=%%I", "build-runs\\%BUILD_ID%", "--distpath", "--workpath", "--specpath"):
            self.assertIn(marker, self.batch)

    def test_build_does_not_remove_shared_locked_dist_or_build_directories(self):
        self.assertNotIn("if exist dist\\Folio rmdir", self.batch)
        self.assertNotIn("if exist build\\Folio rmdir", self.batch)
        self.assertIn("--clean", self.batch)  # Cleans only this run's isolated work path.

    def test_pyinstaller_resources_use_absolute_paths(self):
        self.assertIn('--add-data "%PROJECTDIR%\\index.html;."', self.batch)
        self.assertIn('--add-data "%PROJECTDIR%\\assets\\page-flip.browser.js;assets"', self.batch)
        self.assertIn('--add-data "%PROJECTDIR%\\assets\\PAGE_FLIP_LICENSE.txt;assets"', self.batch)
        self.assertIn('--icon "%PROJECTDIR%\\assets\\Folio.ico"', self.batch)
        self.assertIn('"%PROJECTDIR%\\app.py"', self.batch)
        self.assertIn("--exclude-module webview.platforms.android", self.batch)
        self.assertIn("--exclude-module numpy.f2py.tests", self.batch)
        self.assertIn('--paths "%PROJECTDIR%"', self.batch)
        self.assertNotIn('--add-data "index.html;."', self.batch)

    def test_sources_are_checked_before_pyinstaller(self):
        for name in ("BUILDER_VERSION.txt", "app.py", "server.py", "index.html", "requirements-build.txt", "Folio-Setup.iss", "install_prerequisites.ps1", "assets\\Folio.ico"):
            self.assertIn(name, self.batch)
        self.assertIn("Build imports: OK", self.batch)
        self.assertIn("findstr /x /c:\"1.4.9\"", self.batch)
        self.assertIn("_internal", self.batch)

    def test_frozen_exe_smoke_test_runs_before_inno_setup(self):
        smoke = self.batch.index("--diagnose")
        inno = self.batch.index('"%ISCC%" /Qp')
        self.assertLess(smoke, inno)
        self.assertIn("--contents-directory _internal", self.batch)
        self.assertIn("_internal\\index.html", self.batch)
        self.assertIn("_internal\\assets\\page-flip.browser.js", self.batch)
        app = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("def run_bundle_diagnostics()", app)
        self.assertIn("check_frozen_python", app)
        self.assertIn('if "--diagnose" in sys.argv', app)
        for module in ("webview", "clr_loader", "pythonnet", "psutil", "numpy", "av", "sherpa_onnx"):
            self.assertIn(f'"{module}"', app)

    def test_build_dependencies_are_pinned_to_known_working_versions(self):
        requirements = (ROOT / "requirements-build.txt").read_text(encoding="utf-8")
        for package in ("pywebview==6.2.1", "psutil==7.2.2", "numpy==2.5.5", "av==19.1.0", "sherpa-onnx==2.0.4", "pyinstaller==6.22.3"):
            self.assertIn(package, requirements)

    def test_inno_uses_current_build_paths_from_environment(self):
        for name in ("FOLIO_DIST_DIR", "FOLIO_SETUP_DIR", "FOLIO_PROJECT_DIR"):
            self.assertIn(name, self.batch)
            self.assertIn(f'GetEnv("{name}")', self.iss)
        self.assertIn('Source: "{#MyDistDir}\\Folio\\*"', self.iss)
        self.assertIn('Source: "{#MyProjectDir}\\redist\\python-3.13.17-amd64.exe"', self.iss)
        self.assertIn('SetupIconFile={#MyProjectDir}\\assets\\Folio.ico', self.iss)

    def test_batch_files_use_cmd_safe_encoding_and_crlf(self):
        for name in ("build_installer.bat", "build_windows.bat", "check_project.bat", "run_dev_windows.bat"):
            data = (ROOT / name).read_bytes()
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"), name)
            self.assertGreater(data.count(b"\r\n"), 0, name)
            self.assertEqual(data.count(b"\n"), data.count(b"\r\n"), name)
            self.assertIn(b"@echo off", data, name)

    def test_downloads_are_staged_and_size_checked(self):
        self.assertIn(".download", self.batch)
        self.assertIn("Move-Item -Force", self.batch)
        self.assertIn("unexpectedly small", self.batch)
        self.assertIn("incomplete", self.batch)

    def test_installer_output_is_unique_and_not_overwritten(self):
        self.assertIn("installer-output\\%BUILD_ID%", self.batch)
        self.assertIn("%SETUPDIR%\\Folio-Setup.exe", self.batch)


if __name__ == "__main__":
    unittest.main()
