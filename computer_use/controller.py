from __future__ import annotations

from pathlib import Path

from .input import InputController
from .models import ActionResult, ResolvedTarget, SelectorSpec, VerificationPlan
from .recover import RecoveryManager
from .screen import ScreenCapture
from .selectors import TargetResolver
from .verify import Verifier
from .vision import ClawbotVisionClient
from .windows import WindowManager


class ComputerUseController:
    def __init__(self, failsafe: bool = True) -> None:
        self.screen = ScreenCapture()
        self.windows = WindowManager()
        self.inputs = InputController(failsafe=failsafe)
        self.vision = ClawbotVisionClient()
        self.resolver = TargetResolver(
            screen_capture=self.screen,
            window_manager=self.windows,
            vision_client=self.vision,
        )
        self.verifier = Verifier(window_manager=self.windows)
        self.recovery = RecoveryManager(window_manager=self.windows)
        self.artifacts_dir = Path.cwd() / ".artifacts"
        self.artifacts_dir.mkdir(exist_ok=True)

    def observe(self, path: str | Path | None = None, region=None):
        out_path = Path(path) if path else self.artifacts_dir / "observation.png"
        return self.screen.capture(region=region, path=out_path)

    def resolve(self, selector: SelectorSpec, allow_clawbot: bool = False) -> ResolvedTarget:
        return self.resolver.resolve(selector=selector, allow_clawbot=allow_clawbot)

    def click(
        self,
        selector: SelectorSpec,
        button: str = "left",
        clicks: int = 1,
        human: bool = False,
        allow_clawbot: bool = False,
        verification: VerificationPlan | None = None,
        retries: int = 2,
    ) -> ActionResult:
        errors: list[str] = []
        for attempt in range(1, retries + 1):
            if attempt > 1:
                self.recovery.refocus(selector)

            try:
                target = self.resolve(selector=selector, allow_clawbot=allow_clawbot)
            except Exception as exc:
                errors.append(str(exc))
                continue

            point = self.recovery.nudge_point(target, attempt)
            before = self._capture_for_verification(target, verification)
            self.inputs.click_point(point, button=button, clicks=clicks, human=human)
            after = self._capture_for_verification(target, verification)
            verified, details = self.verifier.run(verification, before_image=before, after_image=after, target=target)
            if verified:
                return ActionResult(
                    success=True,
                    message=f"Click succeeded via {target.source}.",
                    attempts=attempt,
                    target=target,
                    verification=details,
                )
            errors.append(f"attempt {attempt} verification failed: {details}")

        return ActionResult(success=False, message="Click failed.", attempts=retries, errors=errors)

    def type_into(
        self,
        selector: SelectorSpec,
        text: str,
        human: bool = False,
        paste: bool = False,
        allow_clawbot: bool = False,
        verification: VerificationPlan | None = None,
        retries: int = 2,
    ) -> ActionResult:
        focus_plan = VerificationPlan(
            expected_focus_name=selector.name if selector.name else None,
            post_delay=0.15,
            timeout=max(1.0, selector.timeout),
        )
        click_result = self.click(
            selector=selector,
            human=human,
            allow_clawbot=allow_clawbot,
            verification=focus_plan if selector.name else None,
            retries=retries,
        )
        if not click_result.success:
            return click_result

        if paste:
            before = self._capture_for_verification(click_result.target, verification) if click_result.target else None
            self.inputs.paste_text(text)
        else:
            before = self._capture_for_verification(click_result.target, verification) if click_result.target else None
            self.inputs.type_text(text, human=human)

        after = self._capture_for_verification(click_result.target, verification) if click_result.target else None
        verified, details = self.verifier.run(verification, before_image=before, after_image=after, target=click_result.target)
        return ActionResult(
            success=verified,
            message="Text entry succeeded." if verified else "Text entry failed verification.",
            attempts=click_result.attempts,
            target=click_result.target,
            verification=details,
            errors=[] if verified else ["Typing verification failed."],
        )

    def hotkey(self, *keys: str, verification: VerificationPlan | None = None) -> ActionResult:
        self.inputs.hotkey(*keys)
        verified, details = self.verifier.run(verification)
        return ActionResult(
            success=verified,
            message="Hotkey succeeded." if verified else "Hotkey failed verification.",
            verification=details,
            errors=[] if verified else ["Hotkey verification failed."],
        )

    def describe_with_clawbot(self, prompt: str, region=None) -> dict:
        image = self.screen.capture(region=region)
        temp_path, image_prep = self.vision.write_temp_image(
            image,
            purpose="auto",
            prompt=prompt,
        )
        try:
            return self.vision.analyze(
                image_path=temp_path,
                prompt=prompt,
                image_prep_metadata=image_prep,
            )
        finally:
            temp_path.unlink(missing_ok=True)

    def _capture_for_verification(self, target: ResolvedTarget, verification: VerificationPlan | None):
        if verification is None or not verification.require_state_change:
            return None
        return self.screen.capture(region=target.rect.expand(12))
