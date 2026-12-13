"""Браузерные тесты Selenium: вход, регистрация и скрытая админ-панель."""

from __future__ import annotations

import uuid

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

pytestmark = pytest.mark.selenium

TIMEOUT = 30


def wait_url(driver, part: str, timeout: int = TIMEOUT) -> None:
    WebDriverWait(driver, timeout).until(lambda current: part in current.current_url)


def wait_css(driver, selector: str, timeout: int = TIMEOUT):
    return WebDriverWait(driver, timeout).until(
        lambda current: current.find_element(By.CSS_SELECTOR, selector)
    )


def open_login(driver, base_url: str) -> None:
    driver.get(f"{base_url}/")
    wait_css(driver, ".auth-card")


def ui_login(driver, base_url: str, account) -> None:
    open_login(driver, base_url)
    driver.find_element(By.CSS_SELECTOR, "input[type='text']").send_keys(account.email)
    driver.find_element(By.CSS_SELECTOR, "input[type='password']").send_keys(account.password)
    driver.find_element(By.CSS_SELECTOR, ".auth-submit").click()
    wait_url(driver, "/chats")
    wait_css(driver, ".home")


def test_login_page_shows_brand_and_rejects_wrong_password(driver, web_app, new_account):
    account = new_account()
    open_login(driver, web_app["base_url"])

    brand = driver.find_element(By.CSS_SELECTOR, ".auth-brand")
    assert "ART" in brand.text

    driver.find_element(By.CSS_SELECTOR, "input[type='text']").send_keys(account.email)
    driver.find_element(By.CSS_SELECTOR, "input[type='password']").send_keys("WrongPass123!")
    driver.find_element(By.CSS_SELECTOR, ".auth-submit").click()

    error = WebDriverWait(driver, TIMEOUT).until(
        lambda current: current.find_element(By.CSS_SELECTOR, ".auth-error")
    )
    assert "Неверная почта или пароль" in error.text
    assert "/chats" not in driver.current_url


def test_registration_through_ui_opens_chats(driver, web_app):
    email = f"ui{uuid.uuid4().hex[:12]}@mer.ci.nsu.ru"
    open_login(driver, web_app["base_url"])

    driver.find_element(By.CSS_SELECTOR, ".auth-switch a").click()
    wait_css(driver, "input[placeholder='Повторите новый пароль']")

    driver.find_element(By.CSS_SELECTOR, "input[type='text']").send_keys(email)
    passwords = driver.find_elements(By.CSS_SELECTOR, "input[type='password']")
    assert len(passwords) == 2
    passwords[0].send_keys("Password123!")
    passwords[1].send_keys("Password123!")
    driver.find_element(By.XPATH, "//button[contains(., 'Зарегистрироваться')]").click()

    wait_url(driver, "/chats")
    wait_css(driver, ".home")
    assert email in driver.execute_script("return sessionStorage.getItem('art-user') || ''")


def test_admin_panel_unlocks_after_twenty_version_clicks(driver, web_app, main_admin):
    ui_login(driver, web_app["base_url"], main_admin)
    driver.find_element(By.CSS_SELECTOR, ".dots-button").click()

    version_selector = "//button[contains(., 'Версия 1.1.5')]"
    WebDriverWait(driver, TIMEOUT).until(
        lambda current: current.find_element(By.XPATH, version_selector)
    )
    admin_selector = "//button[contains(., 'Админ-панель')]"
    assert driver.find_elements(By.XPATH, admin_selector) == []

    for _ in range(20):
        driver.find_element(By.XPATH, version_selector).click()

    admin_button = WebDriverWait(driver, TIMEOUT).until(
        lambda current: current.find_element(By.XPATH, admin_selector)
    )
    admin_button.click()

    wait_url(driver, "/admin-panel")
    wait_css(driver, ".admin-page")
    assert "Панель управления" in driver.find_element(By.CSS_SELECTOR, ".admin-heading").text


def test_regular_user_is_redirected_from_admin_panel(driver, web_app, new_account):
    account = new_account()
    ui_login(driver, web_app["base_url"], account)

    driver.get(f"{web_app['base_url']}/admin-panel")
    wait_url(driver, "/chats")
    wait_css(driver, ".home")
    assert driver.find_elements(By.CSS_SELECTOR, ".admin-page") == []
