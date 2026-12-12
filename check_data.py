import argparse
import csv
import sys
from pathlib import Path


def read_csv(input_path):
    """读取 CSV，检查表头和各行的列数。"""
    with input_path.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        reader = csv.DictReader(file, strict=True)
        fieldnames = reader.fieldnames

        if not fieldnames:
            raise ValueError("CSV 文件为空，或缺少表头。")

        if any(not name.strip() for name in fieldnames):
            raise ValueError("表头包含空列名。")

        if len(fieldnames) != len(set(fieldnames)):
            raise ValueError("表头包含重复列名。")

        rows = []

        for row_number, row in enumerate(reader, start=1):
            if None in row or any(
                value is None for value in row.values()
            ):
                raise ValueError(
                    f"数据第 {row_number} 行的列数与表头不一致。"
                )

            rows.append(row)

    return fieldnames, rows


def inspect_rows(rows):
    """检查数据，显示问题及汇总，不修改数据。"""
    missing_count = 0
    duplicate_count = 0
    whitespace_count = 0
    seen_rows = {}

    print("\n开始检查数据：")

    for row_number, row in enumerate(rows, start=1):
        for column_name, value in row.items():
            if value.strip() == "":
                missing_count += 1
                print(
                    f"数据第 {row_number} 行，"
                    f"{column_name} 列：存在缺失值"
                )

            if value != value.strip():
                whitespace_count += 1
                print(
                    f"数据第 {row_number} 行，"
                    f"{column_name} 列：存在首尾空白，"
                    f"原值为 {value!r}"
                )

        row_key = tuple(row.items())

        if row_key in seen_rows:
            duplicate_count += 1
            print(
                f"数据第 {row_number} 行："
                f"与第 {seen_rows[row_key]} 行重复"
            )
        else:
            seen_rows[row_key] = row_number

    print("\n=== 数据质量检查汇总 ===")
    print(f"数据行数：{len(rows)}")
    print(f"缺失单元格：{missing_count}")
    print(f"重复行：{duplicate_count}")
    print(f"首尾空白单元格：{whitespace_count}")


def clean_rows(rows):
    """去掉首尾空白，再去重；保留首次出现的记录。"""
    cleaned_rows = []
    seen = set()
    removed_count = 0

    for row in rows:
        cleaned_row = {}

        for column_name, value in row.items():
            cleaned_row[column_name] = value.strip()

        row_key = tuple(cleaned_row.items())

        if row_key in seen:
            removed_count += 1
        else:
            seen.add(row_key)
            cleaned_rows.append(cleaned_row)

    return cleaned_rows, removed_count


def write_csv(output_path, fieldnames, rows):
    """创建新的 CSV；如果目标文件已存在，则拒绝覆盖。"""
    with output_path.open(
        "x", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(
        description="检查 CSV 数据质量，可选去除首尾空白并去重。"
    )
    parser.add_argument(
        "input",
        type=Path,
        help="输入 CSV 文件路径，要求 UTF-8 编码",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="执行清洗：去掉首尾空白，再删除重复记录",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="清洗结果的保存路径，必须是尚不存在的文件",
    )

    args = parser.parse_args()

    if args.clean and args.output is None:
        parser.error("使用 --clean 时必须同时指定 --output。")

    if args.output is not None and not args.clean:
        parser.error("--output 必须与 --clean 一起使用。")

    input_path = args.input.resolve()
    output_path = (
        args.output.resolve() if args.output is not None else None
    )

    if output_path == input_path:
        parser.error("输出路径不能与输入路径相同。")

    try:
        fieldnames, rows = read_csv(input_path)

        print("数据质量检查工具")
        print(f"读取文件：{input_path}")
        inspect_rows(rows)

        if not args.clean:
            print("\n仅执行检查，未修改或生成数据文件。")
            return 0

        cleaned_rows, removed_count = clean_rows(rows)
        write_csv(output_path, fieldnames, cleaned_rows)

        print("\n=== 清洗结果 ===")
        print(f"清洗前行数：{len(rows)}")
        print(f"清洗后行数：{len(cleaned_rows)}")
        print(f"清洗时删除重复行数：{removed_count}")
        print(f"清洗结果已保存到：{output_path}")
        print("原始文件未修改，缺失值未自动填补。")
        return 0

    except FileExistsError:
        print(
            "错误：输出文件已存在，请使用新的输出文件名。",
            file=sys.stderr,
        )
    except UnicodeDecodeError:
        print(
            "错误：无法按 UTF-8 读取，请检查文件编码。",
            file=sys.stderr,
        )
    except (OSError, csv.Error, ValueError) as error:
        print(f"错误：{error}", file=sys.stderr)

    return 1


if __name__ == "__main__":
    sys.exit(main())