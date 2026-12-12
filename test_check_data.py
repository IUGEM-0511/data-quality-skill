import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SAMPLE = (
    "name,age,city\n"
    "Alice,25,Sydney\n"
    "Bob,,Melbourne\n"
    "Alice,25,Sydney\n"
    "Charlie,30, Brisbane\n"
)


class DataQualityTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.work_dir = Path(self.temp_dir.name)

        self.script_path = (
            Path(__file__).resolve().parent / "check_data.py"
        )
        self.input_path = self.work_dir / "input.csv"
        self.output_path = self.work_dir / "result.csv"

    def run_tool(self, csv_text, *options):
        self.input_path.write_text(csv_text, encoding="utf-8")

        return subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                str(self.script_path),
                str(self.input_path),
                *options,
            ],
            cwd=self.work_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
        )

    def run_clean(self, csv_text):
        return self.run_tool(
            csv_text,
            "--clean",
            "--output",
            str(self.output_path),
        )

    def read_output(self):
        with self.output_path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:
            return list(csv.DictReader(file))

    def test_check_only(self):
        result = self.run_tool(SAMPLE)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("缺失单元格：1", result.stdout)
        self.assertIn("重复行：1", result.stdout)
        self.assertIn("首尾空白单元格：1", result.stdout)

        # 只检查时，目录里应当只有输入文件。
        self.assertEqual(
            set(self.work_dir.iterdir()),
            {self.input_path},
        )
        self.assertEqual(
            self.input_path.read_text(encoding="utf-8"),
            SAMPLE,
        )

    def test_cleaning_and_original_preserved(self):
        result = self.run_clean(SAMPLE)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.read_output(),
            [
                {"name": "Alice", "age": "25", "city": "Sydney"},
                {"name": "Bob", "age": "", "city": "Melbourne"},
                {"name": "Charlie", "age": "30", "city": "Brisbane"},
            ],
        )
        self.assertEqual(
            self.input_path.read_text(encoding="utf-8"),
            SAMPLE,
        )

    def test_duplicates_after_trimming(self):
        result = self.run_clean(
            "name,age\nAlice,25\n Alice ,25\n"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.read_output()), 1)
        self.assertIn("重复行：0", result.stdout)
        self.assertIn("清洗时删除重复行数：1", result.stdout)

    def test_invalid_csv_rejected(self):
        cases = [
            ("name,age\nAlice,25,Sydney\n", "列数与表头不一致"),
            ("name,age,city\nBob,25\n", "列数与表头不一致"),
            ("name,name\nAlice,Bob\n", "重复列名"),
        ]

        for csv_text, expected_error in cases:
            with self.subTest(expected_error=expected_error):
                result = self.run_clean(csv_text)

                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected_error, result.stderr)
                self.assertFalse(self.output_path.exists())

    def test_existing_output_preserved(self):
        self.output_path.write_text("KEEP", encoding="utf-8")

        result = self.run_clean(SAMPLE)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("输出文件已存在", result.stderr)
        self.assertEqual(
            self.output_path.read_text(encoding="utf-8"),
            "KEEP",
        )

    def test_input_cannot_be_output(self):
        result = self.run_tool(
            SAMPLE,
            "--clean",
            "--output",
            str(self.input_path),
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("输出路径不能与输入路径相同", result.stderr)
        self.assertEqual(
            self.input_path.read_text(encoding="utf-8"),
            SAMPLE,
        )

    def test_clean_requires_output(self):
        result = self.run_tool(SAMPLE, "--clean")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("必须同时指定 --output", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)