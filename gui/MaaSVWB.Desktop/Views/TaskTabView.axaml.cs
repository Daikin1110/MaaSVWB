using Avalonia;
using Avalonia.Controls;
using MaaSVWB.Desktop.Services;

namespace MaaSVWB.Desktop.Views;

public partial class TaskTabView : UserControl
{
    public TaskTabView()
    {
        InitializeComponent();
        ShowNotice();
    }

    protected override void OnAttachedToVisualTree(VisualTreeAttachmentEventArgs e)
    {
        base.OnAttachedToVisualTree(e);
        ChtText.Changed += ShowNotice;
        ShowNotice();
    }

    protected override void OnDetachedFromVisualTree(VisualTreeAttachmentEventArgs e)
    {
        ChtText.Changed -= ShowNotice;
        base.OnDetachedFromVisualTree(e);
    }

    private void ShowNotice() => ChtNotice.IsVisible = ChtText.Enabled;
}
