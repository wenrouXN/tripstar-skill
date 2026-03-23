#!/usr/bin/env python3
"""
TripStar Skill CLI 入口脚本

使用方法:
    python scripts/plan_trip.py --city 北京 --days 3
    python scripts/plan_trip.py --input request.json --output result.json
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from tripstar_skill import TripStarSkill
from tripstar_skill.models.schemas import TripRequest


def parse_date(date_str: str) -> datetime:
    """解析日期字符串"""
    return datetime.strptime(date_str, "%Y-%m-%d")


def format_date(date: datetime) -> str:
    """格式化日期为字符串"""
    return date.strftime("%Y-%m-%d")


def create_request_from_args(args) -> TripRequest:
    """从命令行参数创建请求"""
    # 计算日期
    if args.start_date:
        start_date = parse_date(args.start_date)
    else:
        # 默认从明天开始
        start_date = datetime.now() + timedelta(days=1)

    if args.end_date:
        end_date = parse_date(args.end_date)
    else:
        # 根据天数计算结束日期
        end_date = start_date + timedelta(days=args.days - 1)

    # 解析偏好
    preferences = []
    if args.preferences:
        preferences = [p.strip() for p in args.preferences.split(",")]

    return TripRequest(
        city=args.city,
        start_date=format_date(start_date),
        end_date=format_date(end_date),
        travel_days=args.days,
        transportation=args.transportation,
        accommodation=args.accommodation,
        preferences=preferences,
        free_text_input=args.requirements,
    )


def load_request_from_file(file_path: str) -> TripRequest:
    """从 JSON 文件加载请求"""
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return TripRequest(**data)


def save_result_to_file(result: dict, file_path: str):
    """保存结果到 JSON 文件"""
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"✅ 结果已保存到: {file_path}")


def print_result(result: dict):
    """打印结果到控制台"""
    if not result.get("success"):
        print(f"❌ 错误: {result.get('message', '未知错误')}")
        return

    data = result.get("data", {})

    print("\n" + "=" * 60)
    print(f"🌟 {data.get('city', '未知城市')} 旅行计划")
    print("=" * 60)
    print(f"📅 日期: {data.get('start_date')} 至 {data.get('end_date')}")
    print(f"📝 建议: {data.get('overall_suggestions', '无')}")

    # 预算信息
    budget = data.get("budget", {})
    if budget:
        print("\n💰 预算概览:")
        print(f"   景点门票: ¥{budget.get('total_attractions', 0)}")
        print(f"   酒店住宿: ¥{budget.get('total_hotels', 0)}")
        print(f"   餐饮费用: ¥{budget.get('total_meals', 0)}")
        print(f"   交通费用: ¥{budget.get('total_transportation', 0)}")
        print(f"   总计: ¥{budget.get('total', 0)}")

    # 每日行程
    days = data.get("days", [])
    for day in days:
        print(f"\n📍 第{day.get('day_index', 0) + 1}天 ({day.get('date', '')})")
        print(f"   描述: {day.get('description', '无')}")

        # 酒店
        hotel = day.get("hotel")
        if hotel:
            print(f"   🏨 酒店: {hotel.get('name')} ({hotel.get('price_range')})")

        # 景点
        attractions = day.get("attractions", [])
        if attractions:
            print(f"   🎯 景点:")
            for attr in attractions:
                print(f"      - {attr.get('name')} ({attr.get('category')})")

        # 餐饮
        meals = day.get("meals", [])
        if meals:
            print(f"   🍽️  餐饮:")
            for meal in meals:
                meal_type = {
                    "breakfast": "早餐",
                    "lunch": "午餐",
                    "dinner": "晚餐",
                }.get(meal.get("type", ""), meal.get("type", ""))
                print(f"      - {meal_type}: {meal.get('name')}")

    # 天气信息
    weather = data.get("weather_info", [])
    if weather:
        print("\n🌤️  天气预报:")
        for w in weather[:3]:  # 只显示前3天
            print(
                f"   {w.get('date')}: 白天{w.get('day_weather')} {w.get('day_temp')}°C, "
                f"夜间{w.get('night_weather')} {w.get('night_temp')}°C"
            )

    print("\n" + "=" * 60)


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="TripStar 智能旅行规划 CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 基础用法
  python scripts/plan_trip.py --city 北京 --days 3

  # 完整参数
  python scripts/plan_trip.py \\
    --city 北京 \\
    --start-date 2025-06-01 \\
    --end-date 2025-06-03 \\
    --days 3 \\
    --transportation 公共交通 \\
    --accommodation 经济型酒店 \\
    --preferences "历史文化,美食" \\
    --output result.json

  # 从文件输入
  python scripts/plan_trip.py --input request.json --output result.json
        """,
    )

    # 输入方式
    parser.add_argument("--input", "-i", type=str, help="从 JSON 文件加载请求")

    # 基本参数
    parser.add_argument("--city", "-c", type=str, help="目的地城市")
    parser.add_argument("--days", "-d", type=int, default=3, help="旅行天数 (默认: 3)")
    parser.add_argument(
        "--start-date", "-s", type=str, help="开始日期 (YYYY-MM-DD, 默认: 明天)"
    )
    parser.add_argument("--end-date", "-e", type=str, help="结束日期 (YYYY-MM-DD)")

    # 详细参数
    parser.add_argument(
        "--transportation",
        "-t",
        type=str,
        default="公共交通",
        help="交通方式 (默认: 公共交通)",
    )
    parser.add_argument(
        "--accommodation",
        "-a",
        type=str,
        default="经济型酒店",
        help="住宿偏好 (默认: 经济型酒店)",
    )
    parser.add_argument(
        "--preferences",
        "-p",
        type=str,
        help="旅行偏好，逗号分隔 (如: 历史文化,美食,自然风光)",
    )
    parser.add_argument(
        "--requirements",
        "-r",
        type=str,
        help="额外要求 (如: 希望多安排一些博物馆)",
    )

    # 输出参数
    parser.add_argument("--output", "-o", type=str, help="输出结果到 JSON 文件")
    parser.add_argument(
        "--json", "-j", action="store_true", help="仅输出 JSON 格式到控制台"
    )
    parser.add_argument(
        "--quiet", "-q", action="store_true", help="静默模式，只输出结果"
    )

    args = parser.parse_args()

    try:
        # 创建请求
        if args.input:
            if not Path(args.input).exists():
                print(f"❌ 输入文件不存在: {args.input}")
                sys.exit(1)
            request = load_request_from_file(args.input)
        else:
            if not args.city:
                print("❌ 必须指定城市 (--city) 或使用输入文件 (--input)")
                parser.print_help()
                sys.exit(1)
            request = create_request_from_args(args)

        if not args.quiet:
            print(f"🚀 开始规划 {request.city} 的 {request.travel_days} 天旅行...")

        # 初始化 Skill 并执行规划
        skill = TripStarSkill()
        trip_plan = await skill.plan_trip(request)

        # 构建响应
        from tripstar_skill.services.knowledge_graph_service import (
            build_knowledge_graph,
        )

        result = {
            "success": True,
            "message": "旅行计划生成成功",
            "data": trip_plan.model_dump(),
            "graph_data": build_knowledge_graph(trip_plan),
        }

        # 输出结果
        if args.output:
            save_result_to_file(result, args.output)

        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif not args.quiet:
            print_result(result)

    except KeyboardInterrupt:
        print("\n⚠️  用户取消操作")
        sys.exit(130)
    except Exception as e:
        print(f"❌ 错误: {str(e)}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
