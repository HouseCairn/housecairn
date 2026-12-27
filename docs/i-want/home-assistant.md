# Connect Home Assistant

Home Assistant is optional. HouseCairn works fully without it.

## Two ways to use them together

- **The Home Assistant app** runs HouseCairn inside Home Assistant and opens it in the sidebar.
  See the [Home Assistant app](https://github.com/HouseCairn/home-assistant-addons).
- **The integration**, installed with HACS, shows the tasks of a home as sensors and a to-do
  list in Home Assistant. It can mark a task done. See the
  [integration](https://github.com/HouseCairn/home-assistant-housecairn).

The steps on the Home Assistant side are in the documentation of the integration. This page
covers what you do in HouseCairn.

## Give it a token

The integration needs a token that you create in HouseCairn.

1. Open **More**, then **API tokens**, and create a token (see [API tokens](../screens/api-tokens.md)).
2. Name it, for example *Home Assistant*, and choose the home it may open.
3. Tick **Read** to show the tasks. Add **Write** to mark them done from Home Assistant.
4. Copy the token when it is shown. It is not shown again.

The token never does more than you. Revoke it on the same page if you stop using it.

## Tasks that come back by use

A task can come back by use: every 500 hours of a heat pump, for example. Home Assistant can
send the counter of the device to the task. For that, create a second token with **Post
events** only, and give it to Home Assistant. The counter should only go up: a lower value is
read as a reset. See [Tasks and repeating](../guides/tasks-and-recurrence.md).

## Reminders

Reminders do not go through Home Assistant. See [Be reminded](../guides/notifications.md).

More on [integrations](../integrations/index.md).
