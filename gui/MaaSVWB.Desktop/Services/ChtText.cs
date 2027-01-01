using System.Globalization;
using System.Runtime.CompilerServices;
using System.Text;
using Avalonia;
using Avalonia.Controls;

namespace MaaSVWB.Desktop.Services;

/// <summary>
/// Shows the Simplified Chinese interface in Traditional Chinese (Taiwan), including card titles.
/// Conversion happens only when a control displays text, so settings, logs on disk, recognition
/// and every comparison keep the original strings. Cht/ui.tsv is built by tools/build_cht_ui.py.
/// </summary>
public static class ChtText
{
    private sealed class Source(StyledProperty<string?> property)
    {
        public StyledProperty<string?> Property { get; } = property;
        public string? Text { get; set; }
    }

    private static readonly Lazy<Dictionary<char, (string Key, string Value)[]>> Table = new(Load);
    private static readonly ConditionalWeakTable<AvaloniaObject, Source> Sources = new();
    private static bool _installed, _writing;

    public static bool Enabled { get; private set; }

    /// <summary>Raised on the UI thread after the displayed script changes.</summary>
    public static event Action? Changed;

    /// <summary>0 follows Windows, 1 is Simplified and 2 is Traditional.</summary>
    public static bool IsTraditional(int language, CultureInfo culture) => language switch
    {
        1 => false,
        2 => true,
        _ => culture.Name is "zh-TW" or "zh-HK" or "zh-MO"
            || culture.Name.StartsWith("zh-Hant", StringComparison.OrdinalIgnoreCase),
    };

    public static void Apply(int language)
    {
        Install();
        var enabled = IsTraditional(language, CultureInfo.InstalledUICulture);
        if (enabled == Enabled) return;
        Enabled = enabled;
        foreach (var (target, source) in Sources.ToArray()) Write(target, source);
        Changed?.Invoke();
    }

    public static string Display(string text) => Enabled ? Convert(text) : text;

    /// <summary>A search box accepts either script, whichever one is on screen.</summary>
    public static bool Contains(string text, string query) =>
        text.Contains(query, StringComparison.OrdinalIgnoreCase)
        || Enabled && Convert(text).Contains(query, StringComparison.OrdinalIgnoreCase);

    public static string Convert(string text)
    {
        var table = Table.Value;
        StringBuilder? output = null;
        var i = 0;
        while (i < text.Length)
        {
            var size = 1;
            string? value = null;
            if (table.TryGetValue(text[i], out var entries))
                foreach (var entry in entries) // Longest first.
                    if (string.CompareOrdinal(text, i, entry.Key, 0, entry.Key.Length) == 0)
                    {
                        (size, value) = (entry.Key.Length, entry.Value);
                        break;
                    }
            if (value != null) output ??= new StringBuilder(text, 0, i, text.Length + 16);
            if (output != null)
            {
                if (value != null) output.Append(value);
                else output.Append(text[i]);
            }
            i += size;
        }
        return output?.ToString() ?? text;
    }

    // Buttons, tabs, hints, tooltips, lists and watermarks all end in a TextBlock.
    private static void Install()
    {
        if (_installed) return;
        _installed = true;
        Watch<TextBlock>(TextBlock.TextProperty);
        Watch<Window>(Window.TitleProperty);
    }

    private static void Watch<T>(StyledProperty<string?> property) where T : AvaloniaObject =>
        property.Changed.AddClassHandler<T>((target, args) =>
        {
            if (_writing) return;
            var source = Sources.GetValue(target, _ => new Source(property));
            source.Text = args.NewValue as string;
            if (Enabled) Write(target, source);
        });

    private static void Write(AvaloniaObject target, Source source)
    {
        if (string.IsNullOrEmpty(source.Text)) return;
        var text = Display(source.Text);
        if (target.GetValue(source.Property) == text) return;
        // The current value keeps the binding alive. Its next update arrives here again.
        _writing = true;
        try { target.SetCurrentValue(source.Property, text); }
        finally { _writing = false; }
    }

    private static Dictionary<char, (string Key, string Value)[]> Load()
    {
        using var stream = typeof(ChtText).Assembly.GetManifestResourceStream("MaaSVWB.cht-ui.tsv")
            ?? throw new InvalidOperationException("Missing embedded resource MaaSVWB.cht-ui.tsv");
        using var reader = new StreamReader(stream, Encoding.UTF8);
        List<(string Key, string Value)> rows = [];
        while (reader.ReadLine() is { } line)
            if (line.Split('\t') is [{ Length: > 0 } key, var value]) rows.Add((key, value));
        return rows.GroupBy(row => row.Key[0])
            .ToDictionary(group => group.Key, group => group.OrderByDescending(row => row.Key.Length).ToArray());
    }
}
