import XCTest

final class FoundationUITests: XCTestCase {
    private func launch(_ fixture: String = "completed", category: String? = nil) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments = ["--health-fixture", fixture]
        if let category { app.launchArguments += ["-UIPreferredContentSizeCategoryName", category] }
        app.launch()
        XCTAssertEqual(app.staticTexts["access-request-count"].label, "Access requests: 0")
        XCTAssertEqual(app.staticTexts["source-read-count"].label, "Source reads: 0")
        return app
    }

    private func reveal(_ element: XCUIElement, in app: XCUIApplication) {
        for _ in 0..<8 {
            if element.isHittable { return }
            app.swipeUp()
        }
    }

    private func openSettingsAccess(_ app: XCUIApplication) {
        XCTAssertEqual(app.staticTexts["source-read-count"].label, "Source reads: 1", "Deliberate library entry starts one read")
        app.buttons["open-settings"].tap()
        let access = app.buttons["open-health-access"]
        XCTAssertTrue(access.waitForExistence(timeout: 3))
        reveal(access, in: app)
        XCTAssertTrue(access.isHittable)
        access.tap()
        let request = app.buttons["request-access"]
        XCTAssertTrue(request.waitForExistence(timeout: 3))
        reveal(request, in: app)
        XCTAssertTrue(request.isHittable)
    }

    private func awaitAccessRequest(_ outcome: String, count: Int, in app: XCUIApplication) {
        let status = app.staticTexts["access-status"]
        let requests = app.staticTexts["access-request-count"]
        XCTAssertTrue(status.waitForExistence(timeout: 3))
        XCTAssertTrue(requests.waitForExistence(timeout: 3))
        let reportedOutcome = XCTNSPredicateExpectation(
            predicate: NSPredicate(format: "label CONTAINS %@", outcome), object: status)
        let exactCount = XCTNSPredicateExpectation(
            predicate: NSPredicate(format: "label == %@", "Access requests: \(count)"), object: requests)
        XCTAssertEqual(XCTWaiter.wait(for: [reportedOutcome, exactCount], timeout: 5), .completed)
    }

    private func doneReturnsToLibrary(_ app: XCUIApplication, requests: Int) {
        app.buttons["close-settings"].tap()
        XCTAssertTrue(app.navigationBars["Run library"].waitForExistence(timeout: 3))
        XCTAssertFalse(app.navigationBars["Settings"].exists)
        XCTAssertEqual(app.staticTexts["access-request-count"].label, "Access requests: \(requests)")
        XCTAssertEqual(app.staticTexts["source-read-count"].label, "Source reads: 1", "Settings, access, Done and foregrounding must not add a read")
    }

    func testLaunchNavigateReturnAndRelaunchWithoutAutomaticRequest() {
        let app = launch()
        XCTAssertTrue(app.staticTexts["access-status"].label.contains("Choose when"))
        XCTAssertTrue(app.buttons["request-access"].isEnabled)
        app.buttons["open-library"].tap()
        XCTAssertTrue(app.navigationBars["Run library"].waitForExistence(timeout: 3))
        app.navigationBars.buttons.element(boundBy: 0).tap()
        XCTAssertTrue(app.buttons["request-access"].exists)
        app.terminate()
        app.launch()
        XCTAssertTrue(app.staticTexts["access-status"].label.contains("Choose when"))
    }

    func testCompletionIsNeutralAndRepeatable() {
        let app = launch()
        app.buttons["request-access"].tap()
        let status = app.staticTexts["access-status"]
        let completed = NSPredicate(format: "label CONTAINS 'Request completed'")
        expectation(for: completed, evaluatedWith: status)
        waitForExpectations(timeout: 5)
        XCTAssertFalse(status.label.contains("granted"))
        XCTAssertFalse(status.label.contains("denied"))
        XCTAssertTrue(app.buttons["request-access"].isEnabled)
        app.buttons["open-library"].tap()
        openSettingsAccess(app)
        XCTAssertTrue(status.label.contains("Request completed"))
        let guidance = app.staticTexts["access-guidance"]
        reveal(guidance, in: app)
        XCTAssertTrue(guidance.label.contains("Health or system Settings"))
        XCTAssertTrue(guidance.label.contains("return and Refresh"))
        let request = app.buttons["request-access"]
        reveal(request, in: app); request.tap()
        expectation(for: completed, evaluatedWith: status)
        waitForExpectations(timeout: 5)
        doneReturnsToLibrary(app, requests: 2)
    }

    func testFailureAndReportedCancellationAllowRetry() {
        for fixture in ["failed", "cancelled"] {
            let app = launch(fixture)
            app.buttons["request-access"].tap()
            let outcome = fixture == "failed" ? "request failed" : "Request not completed"
            awaitAccessRequest(outcome, count: 1, in: app)
            XCTAssertTrue(app.buttons["request-access"].isEnabled)
            XCTAssertEqual(app.buttons["request-access"].label, "Retry HealthKit request")
            app.buttons["open-library"].tap()
            XCTAssertTrue(app.navigationBars["Run library"].waitForExistence(timeout: 3))
            openSettingsAccess(app)
            XCTAssertEqual(app.buttons["request-access"].label, "Retry HealthKit request")
            XCTAssertTrue(app.buttons["request-access"].isEnabled)
            app.buttons["request-access"].tap()
            awaitAccessRequest(outcome, count: 2, in: app)
            doneReturnsToLibrary(app, requests: 2)
            app.terminate()
        }
    }

    func testUnavailableLeavesNavigationUsable() {
        let app = launch("unavailable")
        XCTAssertFalse(app.buttons["request-access"].isEnabled)
        XCTAssertTrue(app.staticTexts["access-status"].label.contains("unavailable"))
        app.buttons["open-library"].tap()
        XCTAssertTrue(app.navigationBars["Run library"].waitForExistence(timeout: 3))
        openSettingsAccess(app)
        XCTAssertTrue(app.staticTexts["access-status"].label.contains("unavailable"))
        XCTAssertFalse(app.buttons["request-access"].isEnabled)
        doneReturnsToLibrary(app, requests: 0)
    }

    func testActiveRequestDisablesActionAndBackgroundReturnPreservesNavigation() {
        let app = launch("pending")
        app.buttons["request-access"].tap()
        XCTAssertFalse(app.buttons["request-access"].isEnabled)
        XCUIDevice.shared.press(.home)
        app.activate()
        XCTAssertTrue(app.staticTexts["access-status"].label.contains("in progress"))
        XCTAssertEqual(app.staticTexts["access-request-count"].label, "Access requests: 1")
        XCTAssertEqual(app.staticTexts["source-read-count"].label, "Source reads: 0")
        let library = app.buttons["open-library"]
        expectation(for: NSPredicate(format: "hittable == true"), evaluatedWith: library)
        waitForExpectations(timeout: 3)
        library.tap()
        XCTAssertTrue(app.navigationBars["Run library"].waitForExistence(timeout: 3))
        openSettingsAccess(app)
        XCTAssertTrue(app.staticTexts["access-status"].label.contains("in progress"))
        XCTAssertFalse(app.buttons["request-access"].isEnabled)
        doneReturnsToLibrary(app, requests: 1)
        openSettingsAccess(app)
        XCTAssertFalse(app.buttons["request-access"].isEnabled)
        XCUIDevice.shared.press(.home); app.activate()
        XCTAssertTrue(app.staticTexts["access-status"].label.contains("in progress"))
        doneReturnsToLibrary(app, requests: 1)
    }

    func testActionsReachableAtEveryDynamicTypeSize() {
        let categories = ["UICTContentSizeCategoryXS", "UICTContentSizeCategoryS", "UICTContentSizeCategoryM", "UICTContentSizeCategoryL", "UICTContentSizeCategoryXL", "UICTContentSizeCategoryXXL", "UICTContentSizeCategoryXXXL", "UICTContentSizeCategoryAccessibilityM", "UICTContentSizeCategoryAccessibilityL", "UICTContentSizeCategoryAccessibilityXL", "UICTContentSizeCategoryAccessibilityXXL", "UICTContentSizeCategoryAccessibilityXXXL"]
        for category in categories {
            let app = launch(category: category)
            let request = app.buttons["request-access"]
            reveal(request, in: app)
            XCTAssertTrue(request.isHittable, category)
            XCTAssertFalse(request.label.isEmpty)
            let library = app.buttons["open-library"]
            reveal(library, in: app)
            XCTAssertTrue(library.isHittable, category)
            library.tap()
            XCTAssertTrue(app.navigationBars["Run library"].waitForExistence(timeout: 3))
            app.terminate()
        }
    }
}
