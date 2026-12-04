from django.contrib import admin, messages

from . import services
from .models import Batch, Job, Prompt, ProviderFile


class JobInline(admin.TabularInline):
    model = Job
    extra = 0
    fields = ("rendered_prompt", "status", "response", "error", "batch")
    readonly_fields = ("response", "error", "batch")


class BatchInline(admin.TabularInline):
    model = Batch
    extra = 0
    fields = ("status", "provider_batch_id", "input_file", "created_at", "completed_at")
    readonly_fields = (
        "status",
        "provider_batch_id",
        "input_file",
        "created_at",
        "completed_at",
    )


@admin.register(Prompt)
class PromptAdmin(admin.ModelAdmin):
    list_display = ("name", "provider", "model", "created_at")
    search_fields = ("name",)
    inlines = [JobInline, BatchInline]
    actions = ["check_pending_batches"]

    @admin.action(description="Check provider for updates on pending batches")
    def check_pending_batches(self, request, queryset):
        updated = 0
        for prompt in queryset:
            for batch in prompt.batches.exclude(status__in=Batch.TERMINAL_STATUSES):
                services.poll_batch(batch)
                updated += 1
        self.message_user(request, f"Checked {updated} batch(es).", messages.INFO)


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ("pk", "prompt", "status", "batch", "created_at")
    list_filter = ("status", "prompt", "created_at")
    search_fields = ("rendered_prompt", "error")
    autocomplete_fields = ("files",)
    readonly_fields = ("response", "error", "created_at", "updated_at")


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = (
        "pk",
        "prompt",
        "status",
        "provider_batch_id",
        "created_at",
        "completed_at",
    )
    list_filter = ("status", "prompt")
    readonly_fields = (
        "provider_batch_id",
        "provider_input_file_id",
        "created_at",
        "updated_at",
    )
    actions = ["refresh_status"]

    @admin.action(description="Refresh status from the provider")
    def refresh_status(self, request, queryset):
        for batch in queryset:
            services.poll_batch(batch)
        self.message_user(
            request, f"Refreshed {queryset.count()} batch(es).", messages.INFO
        )


@admin.register(ProviderFile)
class ProviderFileAdmin(admin.ModelAdmin):
    list_display = ("name", "provider", "provider_file_id", "purpose", "uploaded_at")
    list_filter = ("provider", "purpose")
    search_fields = ("name", "provider_file_id")
