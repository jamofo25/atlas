/**
 * @NApiVersion 2.1
 * @NScriptType Suitelet
 * @NModuleScope SameAccount
 */

/**
 * MRD | Bulk Export SL
 *
 * Purpose
 * -------
 * Selection screen for a bulk export. GET shows the rows from a saved search with a check
 * box per row. POST never processes anything: it hands the selected IDs to a Map/Reduce
 * script with N/task and redirects to a status page. A GET with the task ID parameter shows
 * the status page, which refreshes until the task is COMPLETE. Results are emailed by the MR.
 *
 * Flow
 * ----
 * onRequest GET  (no task id) - builds the selection form.
 * onRequest GET  (task id)    - builds the status page.
 * onRequest POST              - submits the MR task and redirects to the status page.
 *
 * Script Parameters
 * -----------------
 * custscript_mrd_xyz_search   (List/Record - Saved Search)
 *     Rows to choose from. Columns must be labeled: internal_id, name.
 */
define(['N/redirect', 'N/runtime', 'N/task', 'N/ui/serverWidget', 'SuiteScripts/Meridian/CommonFunctions/mrd_common_functions'],
    (redirect, runtime, task, ui, meridianFunctions) => {

    const PARAM_SEARCH = 'custscript_mrd_xyz_search';
    const REQUEST_PARAM_TASK_ID = 'custscript_mrd_xyz_task_id';

    const MR_SCRIPT_ID = 'customscript_mrd_mr_xyz_bulk_export';
    const MR_DEPLOYMENT_ID = 'customdeploy_mrd_mr_xyz_bulk_export';
    const MR_PARAM_IDS = 'custscript_mrd_xyz_ids';
    const MR_PARAM_EMAIL = 'custscript_mrd_xyz_email';

    const SL_SCRIPT_ID = 'customscript_mrd_sl_xyz_bulk_export';
    const SL_DEPLOYMENT_ID = 'customdeploy_mrd_sl_xyz_bulk_export';

    const SUBLIST_ID = 'custpage_mrd_xyz_results';
    const FIELD_SELECT = 'custpage_mrd_xyz_select';
    const FIELD_INTERNAL_ID = 'custpage_mrd_xyz_internalid';
    const FIELD_NAME = 'custpage_mrd_xyz_name';
    const FIELD_STATUS = 'custpage_mrd_xyz_status';

    const STATUS_REFRESH_MS = 5000;

    // ------------------------------------------------------------------
    // Shared helpers
    // ------------------------------------------------------------------

    /**
     * Builds the selection form from the saved search.
     * @returns {Form}
     */
    const buildSelectionForm = () => {
        const searchId = runtime.getCurrentScript().getParameter({ name: PARAM_SEARCH });
        if (meridianFunctions.isNullOrEmpty(searchId)) {
            throw new Error(`Missing script parameter: ${PARAM_SEARCH}`);
        }

        const rows = meridianFunctions.getSavedSearchData(searchId);
        const form = ui.createForm({ title: 'Bulk Export' });
        const sublist = form.addSublist({ id: SUBLIST_ID, type: ui.SublistType.LIST, label: 'Rows to export' });
        sublist.addMarkAllButtons();
        sublist.addField({ id: FIELD_SELECT, type: ui.FieldType.CHECKBOX, label: 'Select' });
        sublist.addField({ id: FIELD_INTERNAL_ID, type: ui.FieldType.TEXT, label: 'Internal ID' });
        sublist.addField({ id: FIELD_NAME, type: ui.FieldType.TEXT, label: 'Name' });

        rows.forEach((row, index) => {
            sublist.setSublistValue({ id: FIELD_SELECT, line: index, value: 'T' });
            sublist.setSublistValue({ id: FIELD_INTERNAL_ID, line: index, value: row.internal_id_value });
            sublist.setSublistValue({ id: FIELD_NAME, line: index, value: row.name_value });
        });

        form.addSubmitButton({ label: 'Export' });
        return form;
    };

    /**
     * Builds the status page for a submitted MR task.
     * @param {string} taskId
     * @returns {Form}
     */
    const buildStatusForm = (taskId) => {
        const form = ui.createForm({ title: 'Bulk Export Status' });
        const taskStatus = task.checkStatus({ taskId });
        const isComplete = taskStatus.status === 'COMPLETE';

        const html = isComplete
            ? '<span style="font-size: 24px; font-weight: bold;">Complete. Check your email for the export.</span>'
            : '<span style="font-size: 24px; font-weight: bold;">The export is running. This page refreshes automatically.</span>' +
              `<script>setTimeout(function () { window.location.reload(); }, ${STATUS_REFRESH_MS});</script>`;

        form.addField({ id: FIELD_STATUS, type: ui.FieldType.INLINEHTML, label: 'Status' }).defaultValue = html;
        return form;
    };

    /**
     * Collects the selected internal IDs from the POSTed sublist.
     * @param {ServerRequest} request
     * @returns {string[]}
     */
    const getSelectedIds = (request) => {
        const ids = [];
        const lineCount = request.getLineCount({ group: SUBLIST_ID });

        for (let i = 0; i < lineCount; i++) {
            if (request.getSublistValue({ group: SUBLIST_ID, name: FIELD_SELECT, line: i }) === 'T') {
                ids.push(request.getSublistValue({ group: SUBLIST_ID, name: FIELD_INTERNAL_ID, line: i }));
            }
        }
        return ids;
    };

    // ------------------------------------------------------------------
    // onRequest
    // ------------------------------------------------------------------

    /**
     * @param {Object} scriptContext
     * @param {ServerRequest} scriptContext.request - Incoming request
     * @param {ServerResponse} scriptContext.response - Suitelet response
     */
    const onRequest = (scriptContext) => {
        try {
            const { request, response } = scriptContext;

            if (request.method === 'GET') {
                const taskId = request.parameters[REQUEST_PARAM_TASK_ID];
                response.writePage(taskId ? buildStatusForm(taskId) : buildSelectionForm());
                return;
            }

            const ids = getSelectedIds(request);
            if (!ids.length) {
                throw new Error('Select at least one row to export.');
            }

            const mrTask = task.create({
                taskType: task.TaskType.MAP_REDUCE,
                scriptId: MR_SCRIPT_ID,
                deploymentId: MR_DEPLOYMENT_ID,
                params: {
                    [MR_PARAM_IDS]: ids.join(','),
                    [MR_PARAM_EMAIL]: runtime.getCurrentUser().email
                }
            });
            const mrTaskId = mrTask.submit();
            log.audit('Map/Reduce task submitted', { mrTaskId, rows: ids.length });

            redirect.toSuitelet({
                scriptId: SL_SCRIPT_ID,
                deploymentId: SL_DEPLOYMENT_ID,
                parameters: { [REQUEST_PARAM_TASK_ID]: mrTaskId }
            });
        } catch (e) {
            log.error('Error in onRequest', e);
            scriptContext.response.write(`The request could not be completed: ${e.message || e}`);
        }
    };

    return { onRequest };
});
