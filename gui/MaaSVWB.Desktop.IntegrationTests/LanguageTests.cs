using System.Globalization;
using System.Text.Json;
using Avalonia.Controls;
using MaaSVWB.Desktop.Models;
using MaaSVWB.Desktop.Services;

internal static partial class Program
{
    private static Task InterfaceLanguage()
    {
        var taiwan = CultureInfo.GetCultureInfo("zh-TW");
        var mainland = CultureInfo.GetCultureInfo("zh-CN");
        Check(ChtText.IsTraditional(0, taiwan) && !ChtText.IsTraditional(0, mainland) &&
            ChtText.IsTraditional(2, mainland) && !ChtText.IsTraditional(1, taiwan), "Language choice");
        var saved = JsonSerializer.Deserialize<DesktopPreferences>(
            JsonSerializer.Serialize(new DesktopPreferences { Language = 2 }))!;
        saved.Language = 9;
        Check(saved.Language == 2, "Language roundtrip");

        foreach (var (source, expected) in new[]
        {
            ("保存设置", "儲存設定"), ("地城试炼", "征戰迷城"), ("随从", "從者"), ("返回历史记录", "返回歷史紀錄"),
            ("奇境庆典·爱丽丝 ×3", "奇幻盛宴‧愛麗絲 ×3"), ("奇幻盛宴‧愛麗絲", "奇幻盛宴‧愛麗絲"), ("MaaSVWB v0.25.2", "MaaSVWB v0.25.2"),
        })
            Check(ChtText.Convert(source) == expected, $"{source} became {ChtText.Convert(source)}");

        var changes = 0;
        void Count() => changes++;
        ChtText.Changed += Count;
        var before = new TextBlock { Text = "设置" };
        ChtText.Apply(2);
        try
        {
            var label = new TextBlock { Text = "保存设置" };
            Check(label.Text == "儲存設定", "New text was not converted");
            label.Text = "日志";
            Check(label.Text == "紀錄", "Updated text was not converted");
            Check(ChtText.Contains("随从", "從者") && ChtText.Contains("随从", "随从"), "Search in both scripts");
            ChtText.Apply(1);
            Check(label.Text == "日志" && before.Text == "设置", "Original text was not restored");
            ChtText.Apply(2);
            Check(label.Text == "紀錄" && changes == 3, "Live switch failed");
            const string notice = "此功能需將遊戲切換至簡體中文才能正常運行";
            Check(ChtText.Convert(notice) == notice, "The puzzle notice was reworded");
        }
        finally
        {
            ChtText.Changed -= Count;
            ChtText.Apply(1);
        }
        return Task.CompletedTask;
    }
}
